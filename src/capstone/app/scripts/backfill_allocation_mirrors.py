
import argparse
import asyncio
import os
from pathlib import Path

import aioboto3
from boto3.dynamodb.conditions import Attr
from botocore.exceptions import ClientError
from dotenv import load_dotenv

# Load the existing application .env file.
ENV_PATH = Path(__file__).resolve().parents[1] / ".env"
load_dotenv(ENV_PATH)

AWS_REGION = os.getenv("AWS_REGION", "ap-south-1")
DYNAMODB_TABLE_NAME = os.getenv(
    "DYNAMODB_TABLE_NAME",
    "EmployeeResourceManagement",
)


def build_mirror_item(allocation: dict) -> dict:
    """Build an engineer-partition mirror from a canonical allocation."""

    allocation_id = allocation["allocation_id"]
    engineer_id = allocation["engineer_id"]
    start_date = allocation["start_date"]

    # Copy business attributes, excluding the original DynamoDB keys
    # and GSI attributes.
    mirror_item = {
        key: value
        for key, value in allocation.items()
        if key not in {
            "PK",
            "SK",
            "GSI1PK",
            "GSI1SK",
            "GSI2PK",
            "GSI2SK",
        }
    }

    mirror_item["PK"] = f"ENGINEER#{engineer_id}"
    mirror_item["SK"] = f"ALLOCATION#{start_date}#{allocation_id}"

    return mirror_item


async def get_existing_allocations(table) -> list[dict]:
    """Read all canonical allocation records, handling scan pagination."""

    allocations = []
    scan_kwargs = {
        "FilterExpression": (
            Attr("PK").begins_with("ALLOCATION#")
            & Attr("SK").eq("PROFILE")
        )
    }

    while True:
        response = await table.scan(**scan_kwargs)
        allocations.extend(response.get("Items", []))

        last_key = response.get("LastEvaluatedKey")
        if not last_key:
            break

        scan_kwargs["ExclusiveStartKey"] = last_key

    return allocations


async def get_existing_mirror(table, mirror_item: dict):
    """Read a mirror record using a strongly consistent base-table read."""

    response = await table.get_item(
        Key={
            "PK": mirror_item["PK"],
            "SK": mirror_item["SK"],
        },
        ConsistentRead=True,
    )

    return response.get("Item")


async def create_mirror(table, mirror_item: dict) -> bool:
    """
    Create a mirror only if it does not already exist.

    Returns True if created, False if another copy already exists.
    """

    try:
        await table.put_item(
            Item=mirror_item,
            ConditionExpression=(
                "attribute_not_exists(PK) AND attribute_not_exists(SK)"
            ),
        )
        return True

    except ClientError as error:
        error_code = error.response.get("Error", {}).get("Code")

        if error_code == "ConditionalCheckFailedException":
            return False

        raise


async def run_backfill(apply_changes: bool):
    session = aioboto3.Session()

    async with session.resource(
        "dynamodb",
        region_name=AWS_REGION,
    ) as dynamodb:

        table = await dynamodb.Table(DYNAMODB_TABLE_NAME)

        print(f"Region: {AWS_REGION}")
        print(f"Table: {DYNAMODB_TABLE_NAME}")
        print("Reading existing allocation records...")

        allocations = await get_existing_allocations(table)

        print(f"Canonical allocation records found: {len(allocations)}")

        missing = []
        already_present = 0
        mismatched = []

        for allocation in allocations:
            mirror_item = build_mirror_item(allocation)

            existing_mirror = await get_existing_mirror(
                table,
                mirror_item,
            )

            if existing_mirror is None:
                missing.append(mirror_item)
            elif existing_mirror == mirror_item:
                already_present += 1
            else:
                mismatched.append(mirror_item["SK"])

        print(f"Mirror records already present: {already_present}")
        print(f"Mirror records missing: {len(missing)}")
        print(f"Existing mirror records with different data: {len(mismatched)}")

        if mismatched:
            print("\nERROR: Some existing mirror records differ from canonical data.")
            for key in mismatched:
                print(f"  - {key}")

            raise RuntimeError(
                "Backfill stopped. Investigate mismatched mirror records "
                "before making changes."
            )

        if not apply_changes:
            print("\nDRY RUN ONLY — no records were changed.")

            if missing:
                print(
                    f"{len(missing)} mirror record(s) would be created "
                    "when apply mode is run."
                )
            else:
                print("All required mirror records already exist.")

            return

        print("\nApplying backfill...")

        created = 0
        already_created = 0

        for mirror_item in missing:
            was_created = await create_mirror(table, mirror_item)

            if was_created:
                created += 1
            else:
                # Another copy may have been created between the read
                # and conditional write. Verify that it matches.
                existing_mirror = await get_existing_mirror(
                    table,
                    mirror_item,
                )

                if existing_mirror != mirror_item:
                    raise RuntimeError(
                        "A mirror record appeared with different data: "
                        f"{mirror_item['PK']} / {mirror_item['SK']}"
                    )

                already_created += 1

        print(f"New mirror records created: {created}")
        print(f"Matching records already created: {already_created}")

        # Final verification: every canonical allocation must have
        # a matching mirror record.
        print("\nVerifying all mirror records...")

        verified = 0

        for allocation in allocations:
            mirror_item = build_mirror_item(allocation)

            existing_mirror = await get_existing_mirror(
                table,
                mirror_item,
            )

            if existing_mirror != mirror_item:
                raise RuntimeError(
                    "Verification failed for allocation: "
                    f"{allocation['allocation_id']}"
                )

            verified += 1

        print(f"Verified mirror records: {verified}")
        print("Backfill completed successfully.")


def main():
    parser = argparse.ArgumentParser(
        description="Backfill engineer-partition allocation mirror records."
    )

    parser.add_argument(
        "--apply",
        action="store_true",
        help=(
            "Create missing mirror records."
             " Without this flag, only a dry run is performed."
             ),
    )

    args = parser.parse_args()

    if args.apply:
        print("APPLY MODE: this will write mirror records to DynamoDB.")
        print("Make sure allocation writes are paused before proceeding.")

    asyncio.run(run_backfill(apply_changes=args.apply))


if __name__ == "__main__":
    main()
