"""Archive final business records privately, without deleting or changing source data."""

import csv
import gzip
import hashlib
import io
import json
import os
import sys
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import boto3

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from store import DynamoStore

DELETE_ON = "2029-03-06"
CUTOFF = int(datetime.fromisoformat(DELETE_ON).replace(tzinfo=timezone.utc).timestamp())
PRIVATE_KEYS = {"tokenHash", "manageToken", "lastNotificationId", "createFingerprint"}


def scrub(value):
    if isinstance(value, dict):
        return {k: scrub(v) for k, v in value.items() if k not in PRIVATE_KEYS}
    if isinstance(value, list):
        return [scrub(v) for v in value]
    return value


def business_records(store):
    rows, cursor = [], None
    while True:
        args = {"TableName": store.table, "ConsistentRead": True}
        if cursor:
            args["ExclusiveStartKey"] = cursor
        page = store.client.scan(**args)
        for raw in page.get("Items", []):
            row = store.decode(raw)
            if row["pk"].split("#", 1)[0] not in ("EVENT", "SHIFT", "BOOKING"):
                continue
            if row.get("expiresAt", 0) <= time.time():
                continue
            assert (
                row["expiresAt"] >= CUTOFF
            ), "Shorter-lived record needs a shorter archive expiration"
            rows.append(scrub(row))
        cursor = page.get("LastEvaluatedKey")
        if not cursor:
            return sorted(rows, key=lambda row: row["pk"])


def cell(value):
    text = str(value)
    return (
        "'" + text
        if text.lstrip().startswith(("=", "+", "-", "@"))
        or text.startswith(("\t", "\r", "\n"))
        else text
    )


def main():
    assert os.environ["TABLE_NAME"] == "tream-dev-data"
    account = boto3.client("sts").get_caller_identity()["Account"]
    bucket = os.environ["ARCHIVE_BUCKET"]
    assert bucket == f"tream-{account}-archives"
    client = boto3.client("lambda")
    for name in ("tream-dev-api", "tream-dev-mail"):
        config = client.get_function_configuration(FunctionName=name)
        assert config["LastUpdateStatus"] == "Successful"
        env = config["Environment"]["Variables"]
        assert env["SEASON_CLOSED"] == "true" and env["EMAIL_ENABLED"] == "false"
    assert (
        boto3.client("events").describe_rule(Name="tream-dev-mail")["State"]
        == "DISABLED"
    )
    # Both API and mail are now closed. Allow their prior 25/50-second invocations to finish.
    time.sleep(55)
    s3 = boto3.client("s3")
    block = s3.get_public_access_block(Bucket=bucket)["PublicAccessBlockConfiguration"]
    assert all(block.values()), "Archive bucket must block all public access"
    rules = s3.get_bucket_lifecycle_configuration(Bucket=bucket)["Rules"]
    assert any(
        r.get("Status") == "Enabled"
        and r.get("Filter", {}).get("Prefix") == "seasons/2026/"
        and r.get("Expiration", {}).get("Date").strftime("%Y-%m-%d") == DELETE_ON
        for r in rules
    )
    store = DynamoStore()
    records = business_records(store)
    assert records and any(r["pk"] == "EVENT#2026" for r in records)
    assert records == business_records(
        store
    ), "Business records changed during archival; retry once quiet"
    bookings = [r for r in records if r["pk"].startswith("BOOKING#")]
    shifts = {r["id"]: r for r in records if r["pk"].startswith("SHIFT#")}
    archived_at = datetime.now(timezone.utc).isoformat()
    prefix = (
        "seasons/2026/"
        + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        + "-"
        + os.environ["GITHUB_RUN_ID"]
    )
    data = {
        "schemaVersion": 1,
        "year": 2026,
        "archivedAt": archived_at,
        "deleteOn": DELETE_ON,
        "sourceTable": store.table,
        "records": records,
    }
    csv_buffer = io.StringIO(newline="")
    writer = csv.writer(csv_buffer)
    writer.writerow(
        [
            "Booking ID",
            "Status",
            "Volunteer name",
            "Email",
            "Phone",
            "Shift",
            "Day",
            "Arrive",
            "Leave",
            "Public name",
            "Task preferences",
            "Comment",
            "Record expires UTC",
        ]
    )
    for booking in bookings:
        shift = shifts.get(booking["shiftId"], {})
        writer.writerow(
            [
                cell(v)
                for v in [
                    booking["id"],
                    booking["status"],
                    booking["name"],
                    booking["email"],
                    booking.get("phone", ""),
                    shift.get("name", booking["shiftId"]),
                    shift.get("date", ""),
                    booking["start"],
                    booking["end"],
                    booking["publicName"],
                    "; ".join(p["label"] for p in booking.get("subJobPreferences", [])),
                    booking.get("comment", ""),
                    datetime.fromtimestamp(
                        booking["expiresAt"], timezone.utc
                    ).isoformat(),
                ]
            ]
        )
    schedule = [
        {
            k: v
            for k, v in s.items()
            if k
            not in (
                "roster",
                "pk",
                "revision",
                "expiresAt",
                "startAt",
                "endAt",
                "publicUntil",
            )
        }
        for s in shifts.values()
    ]
    files = {
        "records.json.gz": gzip.compress(
            json.dumps(data, sort_keys=True).encode(), mtime=0
        ),
        "volunteers.csv.gz": gzip.compress(
            ("\ufeff" + csv_buffer.getvalue()).encode(), mtime=0
        ),
        "schedule.json.gz": gzip.compress(
            json.dumps(schedule, sort_keys=True).encode(), mtime=0
        ),
    }
    manifest = {
        "year": 2026,
        "archivedAt": archived_at,
        "deleteOn": DELETE_ON,
        "sourceCommit": os.environ["GITHUB_SHA"],
        "sourceTable": store.table,
        "recordsByType": dict(Counter(r["pk"].split("#", 1)[0] for r in records)),
        "bookingsByStatus": dict(Counter(b["status"] for b in bookings)),
        "credentialsExcluded": True,
        "sourceRecordsUnchanged": True,
        "files": {
            name: {"sha256": hashlib.sha256(body).hexdigest(), "bytes": len(body)}
            for name, body in files.items()
        },
    }
    files["manifest.json"] = json.dumps(manifest, indent=2).encode()
    for name, body in files.items():
        key = prefix + "/" + name
        s3.put_object(
            Bucket=bucket,
            Key=key,
            Body=body,
            ServerSideEncryption="AES256",
            IfNoneMatch="*",
            ContentType=(
                "application/gzip" if name.endswith(".gz") else "application/json"
            ),
            Metadata={
                "delete-on": DELETE_ON,
                "sha256": hashlib.sha256(body).hexdigest(),
            },
        )
        response = s3.get_object(Bucket=bucket, Key=key)
        assert response["ServerSideEncryption"] == "AES256"
        assert (
            hashlib.sha256(response["Body"].read()).digest()
            == hashlib.sha256(body).digest()
        )
    assert records == business_records(
        store
    ), "Unexpected source change; do not mark archival complete"
    print(
        json.dumps(
            {
                "verified": True,
                "archive": f"s3://{bucket}/{prefix}/",
                "deleteOn": DELETE_ON,
                "recordsByType": manifest["recordsByType"],
                "bookingsByStatus": manifest["bookingsByStatus"],
                "sourceRecordsUnchanged": True,
                "realEmailsSent": 0,
            }
        ),
        flush=True,
    )
    with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as out:
        out.write(
            f"Private 2026 archive verified: s3://{bucket}/{prefix}/\n\nRetention deletion: {DELETE_ON}. Source records preserved.\n"
        )


if __name__ == "__main__":
    main()
