
from boto3.dynamodb.conditions import Key


def get_entity_audit_history(
    audit_table,
    entity_type: str,
    entity_id: str,
):
    entity_key = (
        f"{entity_type.upper()}#{entity_id}"
    )

    response = audit_table.query(
        IndexName="EntityAuditIndex",
        KeyConditionExpression=(
            Key("entity_key").eq(entity_key)
        ),
        ScanIndexForward=False,
    )

    return response.get("Items", [])
