"""Permit only the explicitly scoped season-closure changes. Never delete resources."""

import json
import sys

plan = json.load(open(sys.argv[1]))
archive_resources = {
    "aws_s3_bucket.archives",
    "aws_s3_bucket_public_access_block.archives",
    "aws_s3_bucket_server_side_encryption_configuration.archives",
    "aws_s3_bucket_policy.archives",
    "aws_s3_bucket_lifecycle_configuration.archives",
}
updates = {
    "aws_lambda_function.api",
    "aws_lambda_function.mail",
    "aws_lambda_function.feedback",
    "aws_cloudfront_function.routes",
    "aws_cloudwatch_event_rule.mail",
}
for row in plan.get("resource_changes", []):
    change = row["change"]
    if change["actions"] in (["no-op"], ["read"]):
        continue
    address = row["address"]
    if address in archive_resources:
        assert change["actions"] in (["create"], ["update"])
    else:
        assert address in updates, f"Unrelated infrastructure change: {address}"
        assert change["actions"] == ["update"], "No replacements or deletions allowed"
        before, after = change["before"], change["after"]
        if row["type"] == "aws_lambda_function":
            for key in (
                "memory_size",
                "timeout",
                "role",
                "function_name",
                "handler",
                "runtime",
                "reserved_concurrent_executions",
            ):
                assert before.get(key) == after.get(
                    key
                ), f"Unexpected Lambda change: {key}"
            if row["name"] in ("api", "mail"):
                old = before["environment"][0]["variables"]
                new = after["environment"][0]["variables"]
                assert (
                    new["SEASON_CLOSED"] == "true" and new["EMAIL_ENABLED"] == "false"
                )
                assert {
                    k: v
                    for k, v in old.items()
                    if k not in ("SEASON_CLOSED", "EMAIL_ENABLED")
                } == {
                    k: v
                    for k, v in new.items()
                    if k not in ("SEASON_CLOSED", "EMAIL_ENABLED")
                }
        if address == "aws_cloudwatch_event_rule.mail":
            assert after["state"] == "DISABLED"
    print("Allowed season-close change: " + address)
print(
    "Closure plan verified: no data table, organizer account, DNS or certificate changes; no deletions."
)
