
from boto3.dynamodb.conditions import Attr, Key
from boto3.dynamodb.types import TypeSerializer


class DynamoDBAllocationRepository:
    def __init__(self, table):
        self.table = table
        self.client = table.meta.client
        self.table_name = table.name
        self.serializer = TypeSerializer()

    # ---------------------------------------------------------
    # COMMON HELPERS
    # ---------------------------------------------------------

    def _serialize(self, value):
        return self.serializer.serialize(value)

    def _serialize_item(self, item: dict):
        return {
            key: self._serialize(value)
            for key, value in item.items()
        }

    def _build_allocation_item(self, allocation_data: dict):
        allocation_id = allocation_data["allocation_id"]

        return {
            **allocation_data,
            "PK": f"ALLOCATION#{allocation_id}",
            "SK": "PROFILE",
            "GSI1PK": f"ENGINEER#{allocation_data['engineer_id']}",
            "GSI1SK": (
                f"ALLOCATION#{allocation_data['start_date']}"
                f"#{allocation_id}"
            ),
            "GSI2PK": f"PROJECT#{allocation_data['project_id']}",
            "GSI2SK": (
                f"ALLOCATION#{allocation_data['start_date']}"
                f"#{allocation_id}"
            ),
        }

    def _build_engineer_allocation_item(self, allocation_data: dict):
        """
        Build an internal allocation record under the Engineer partition.

        This record allows strongly consistent allocation queries
        without adding another GSI.
        """
        allocation_id = allocation_data["allocation_id"]
        engineer_id = allocation_data["engineer_id"]
        start_date = allocation_data["start_date"]

        # Do not copy canonical keys or GSI attributes.
        item = {
            key: value
            for key, value in allocation_data.items()
            if key not in {
                "PK",
                "SK",
                "GSI1PK",
                "GSI1SK",
                "GSI2PK",
                "GSI2SK",
            }
        }

        item.update({
            "PK": f"ENGINEER#{engineer_id}",
            "SK": f"ALLOCATION#{start_date}#{allocation_id}",
        })

        return item

    def _version_update_action(
        self,
        engineer_id: str,
        expected_version: int,
    ):
        """
        Conditionally increment an Engineer's allocation version.

        Existing Engineer records without allocation_version
        are treated as version 0.
        """
        next_version = expected_version + 1

        return {
            "Update": {
                "TableName": self.table_name,
                "Key": self._serialize_item({
                    "PK": f"ENGINEER#{engineer_id}",
                    "SK": "PROFILE",
                }),
                "ConditionExpression": (
                    "attribute_exists(PK) "
                    "AND attribute_exists(SK) "
                    "AND (attribute_not_exists(#version) "
                    "OR #version = :expected)"
                ),
                "UpdateExpression": "SET #version = :next",
                "ExpressionAttributeNames": {
                    "#version": "allocation_version",
                },
                "ExpressionAttributeValues": self._serialize_item({
                    ":expected": expected_version,
                    ":next": next_version,
                }),
            }
        }

    def _put_action(
        self,
        item: dict,
        condition_expression: str = None,
    ):
        action = {
            "TableName": self.table_name,
            "Item": self._serialize_item(item),
        }

        if condition_expression:
            action["ConditionExpression"] = condition_expression

        return {"Put": action}

    def _delete_action(self, key: dict):
        return {
            "Delete": {
                "TableName": self.table_name,
                "Key": self._serialize_item(key),
            }
        }

    # ---------------------------------------------------------
    # READ OPERATIONS
    # ---------------------------------------------------------

    async def get_by_id(self, allocation_id: str):
        response = await self.table.get_item(
            Key={
                "PK": f"ALLOCATION#{allocation_id}",
                "SK": "PROFILE",
            },
            ConsistentRead=True,
        )

        return response.get("Item")

    async def get_by_engineer_id(self, engineer_id: str):
        """
        Existing GSI1 query.

        Retained for existing read operations.
        """
        items = []

        query_params = {
            "IndexName": "GSI1",
            "KeyConditionExpression": Key("GSI1PK").eq(
                f"ENGINEER#{engineer_id}"
            ),
        }

        while True:
            response = await self.table.query(**query_params)

            items.extend(response.get("Items", []))

            last_key = response.get("LastEvaluatedKey")

            if not last_key:
                break

            query_params["ExclusiveStartKey"] = last_key

        return items

    async def get_by_engineer_id_consistent(self, engineer_id: str):
        """
        Query internal allocation records directly from the base table.

        Unlike GSI1, this query supports strongly consistent reads.
        """
        items = []

        query_params = {
            "KeyConditionExpression": (
                Key("PK").eq(f"ENGINEER#{engineer_id}")
                & Key("SK").begins_with("ALLOCATION#")
            ),
            "ConsistentRead": True,
        }

        while True:
            response = await self.table.query(**query_params)

            items.extend(response.get("Items", []))

            last_key = response.get("LastEvaluatedKey")

            if not last_key:
                break

            query_params["ExclusiveStartKey"] = last_key

        return items

    async def get_by_project_id(self, project_id: str):
        items = []

        query_params = {
            "IndexName": "GSI2",
            "KeyConditionExpression": Key("GSI2PK").eq(
                f"PROJECT#{project_id}"
            ),
        }

        while True:
            response = await self.table.query(**query_params)

            items.extend(response.get("Items", []))

            last_key = response.get("LastEvaluatedKey")

            if not last_key:
                break

            query_params["ExclusiveStartKey"] = last_key

        return items

    async def get_all(self):
        items = []

        scan_params = {
            "FilterExpression": Attr("PK").begins_with(
                "ALLOCATION#"
            )
        }

        while True:
            response = await self.table.scan(**scan_params)

            items.extend(response.get("Items", []))

            last_key = response.get("LastEvaluatedKey")

            if not last_key:
                break

            scan_params["ExclusiveStartKey"] = last_key

        return items

    # ---------------------------------------------------------
    # TRANSACTIONAL CREATE
    # ---------------------------------------------------------

    async def create_transactional(
        self,
        allocation_data: dict,
        engineer_version: int,
    ):
        """
        Atomically:
        1. Increment Engineer allocation version.
        2. Create canonical allocation record.
        3. Create Engineer-partition allocation record.
        """
        canonical_item = self._build_allocation_item(
            allocation_data
        )

        engineer_item = self._build_engineer_allocation_item(
            allocation_data
        )

        transaction_items = [
            self._version_update_action(
                allocation_data["engineer_id"],
                engineer_version,
            ),
            self._put_action(
                canonical_item,
                "attribute_not_exists(PK) "
                "AND attribute_not_exists(SK)",
            ),
            self._put_action(
                engineer_item,
                "attribute_not_exists(PK) "
                "AND attribute_not_exists(SK)",
            ),
        ]

        await self.client.transact_write_items(
            TransactItems=transaction_items,
        )

        return canonical_item

    # ---------------------------------------------------------
    # TRANSACTIONAL UPDATE
    # ---------------------------------------------------------

    async def update_transactional(
        self,
        allocation_id: str,
        allocation_data: dict,
        expected_versions: dict,
    ):
        """
        Atomically:
        1. Increment affected Engineer versions.
        2. Update canonical allocation record.
        3. Maintain the Engineer-partition allocation record.

        expected_versions example:
        {
            "ENG-001": 3,
            "ENG-002": 5
        }
        """
        existing = await self.get_by_id(allocation_id)

        if existing is None:
            return None

        if not allocation_data:
            return existing

        updated_data = {
            **existing,
            **allocation_data,
        }

        updated_data["GSI1PK"] = (
            f"ENGINEER#{updated_data['engineer_id']}"
        )

        updated_data["GSI1SK"] = (
            f"ALLOCATION#{updated_data['start_date']}"
            f"#{allocation_id}"
        )

        updated_data["GSI2PK"] = (
            f"PROJECT#{updated_data['project_id']}"
        )

        updated_data["GSI2SK"] = (
            f"ALLOCATION#{updated_data['start_date']}"
            f"#{allocation_id}"
        )

        old_engineer_id = existing["engineer_id"]
        new_engineer_id = updated_data["engineer_id"]

        old_mirror_key = {
            "PK": f"ENGINEER#{old_engineer_id}",
            "SK": (
                f"ALLOCATION#{existing['start_date']}"
                f"#{allocation_id}"
            ),
        }

        new_mirror_item = self._build_engineer_allocation_item(
            updated_data
        )

        new_mirror_key = {
            "PK": new_mirror_item["PK"],
            "SK": new_mirror_item["SK"],
        }

        transaction_items = []

        # Increment each affected Engineer's version.
        for engineer_id in sorted(expected_versions):
            transaction_items.append(
                self._version_update_action(
                    engineer_id,
                    expected_versions[engineer_id],
                )
            )

        # Replace the canonical allocation record.
        transaction_items.append(
            self._put_action(
                updated_data,
                "attribute_exists(PK) "
                "AND attribute_exists(SK)",
            )
        )

        # If the mirror key changed, remove the old mirror.
        if old_mirror_key != new_mirror_key:
            transaction_items.append(
                self._delete_action(old_mirror_key)
            )

        # Create or replace the new mirror.
        transaction_items.append(
            self._put_action(new_mirror_item)
        )

        await self.client.transact_write_items(
            TransactItems=transaction_items,
        )

        return updated_data

    # ---------------------------------------------------------
    # TRANSACTIONAL DELETE
    # ---------------------------------------------------------

    async def delete_transactional(
        self,
        allocation_id: str,
        engineer_version: int,
    ):
        """
        Atomically:
        1. Increment Engineer allocation version.
        2. Delete canonical allocation.
        3. Delete Engineer-partition allocation record.
        """
        existing = await self.get_by_id(allocation_id)

        if existing is None:
            return None

        engineer_id = existing["engineer_id"]

        mirror_key = {
            "PK": f"ENGINEER#{engineer_id}",
            "SK": (
                f"ALLOCATION#{existing['start_date']}"
                f"#{allocation_id}"
            ),
        }

        transaction_items = [
            self._version_update_action(
                engineer_id,
                engineer_version,
            ),
            {
                "Delete": {
                    "TableName": self.table_name,
                    "Key": self._serialize_item({
                        "PK": f"ALLOCATION#{allocation_id}",
                        "SK": "PROFILE",
                    }),
                    "ConditionExpression": (
                        "attribute_exists(PK) "
                        "AND attribute_exists(SK)"
                    ),
                }
            },
            # Deleting a missing mirror is allowed. This also
            # supports allocations created before mirror records.
            self._delete_action(mirror_key),
        ]

        await self.client.transact_write_items(
            TransactItems=transaction_items,
        )

        return existing

    # ---------------------------------------------------------
    # ORIGINAL NON-TRANSACTIONAL CRUD METHODS
    # Retained for compatibility. The service must switch to
    # the transactional methods for concurrency protection.
    # ---------------------------------------------------------

    async def create(self, allocation_data: dict):
        item = self._build_allocation_item(allocation_data)

        await self.table.put_item(
            Item=item,
            ConditionExpression=(
                "attribute_not_exists(PK) "
                "AND attribute_not_exists(SK)"
            ),
        )

        return item

    async def update(
        self,
        allocation_id: str,
        allocation_data: dict,
    ):
        existing = await self.get_by_id(allocation_id)

        if existing is None:
            return None

        if not allocation_data:
            return existing

        updated_data = {
            **existing,
            **allocation_data,
        }

        updated_data["GSI1PK"] = (
            f"ENGINEER#{updated_data['engineer_id']}"
        )

        updated_data["GSI1SK"] = (
            f"ALLOCATION#{updated_data['start_date']}"
            f"#{allocation_id}"
        )

        updated_data["GSI2PK"] = (
            f"PROJECT#{updated_data['project_id']}"
        )

        updated_data["GSI2SK"] = (
            f"ALLOCATION#{updated_data['start_date']}"
            f"#{allocation_id}"
        )

        updates = []
        expression_names = {}
        expression_values = {}

        for key, value in allocation_data.items():
            attribute_name = f"#{key}"
            attribute_value = f":{key}"

            updates.append(
                f"{attribute_name} = {attribute_value}"
            )

            expression_names[attribute_name] = key
            expression_values[attribute_value] = value

        for key in ("GSI1PK", "GSI1SK", "GSI2PK", "GSI2SK"):
            attribute_name = f"#{key}"
            attribute_value = f":{key}"

            updates.append(
                f"{attribute_name} = {attribute_value}"
            )

            expression_names[attribute_name] = key
            expression_values[attribute_value] = updated_data[key]

        response = await self.table.update_item(
            Key={
                "PK": f"ALLOCATION#{allocation_id}",
                "SK": "PROFILE",
            },
            ConditionExpression=(
                "attribute_exists(PK) "
                "AND attribute_exists(SK)"
            ),
            UpdateExpression="SET " + ", ".join(updates),
            ExpressionAttributeNames=expression_names,
            ExpressionAttributeValues=expression_values,
            ReturnValues="ALL_NEW",
        )

        return response.get("Attributes")

    async def delete(self, allocation_id: str):
        response = await self.table.delete_item(
            Key={
                "PK": f"ALLOCATION#{allocation_id}",
                "SK": "PROFILE",
            },
            ConditionExpression=(
                "attribute_exists(PK) "
                "AND attribute_exists(SK)"
            ),
            ReturnValues="ALL_OLD",
        )

        return response.get("Attributes")
