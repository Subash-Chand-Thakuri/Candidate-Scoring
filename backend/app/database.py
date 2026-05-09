import os

import boto3
from botocore.exceptions import ClientError


TABLE_NAME = os.getenv("DYNAMODB_TABLE_NAME", "candidate_scoring")
ENDPOINT_URL = os.getenv("DYNAMODB_ENDPOINT_URL")
REGION = os.getenv("AWS_REGION", os.getenv("AWS_DEFAULT_REGION", "us-east-1"))

EMAIL_INDEX = "EmailIndex"
TYPE_INDEX = "TypeIndex"

_resource = None


def get_dynamodb():
    """Return a process-wide boto3 DynamoDB resource, creating it lazily.

    Lazy init lets tests start moto's mock_aws before the resource is built.
    """
    global _resource
    if _resource is None:
        kwargs = {"region_name": REGION}
        if ENDPOINT_URL:
            kwargs["endpoint_url"] = ENDPOINT_URL
        _resource = boto3.resource("dynamodb", **kwargs)
    return _resource


def reset_resource():
    """Clear the cached resource. Used by tests between mock_aws contexts."""
    global _resource
    _resource = None


def get_table():
    return get_dynamodb().Table(TABLE_NAME)


def get_db():
    """FastAPI dependency that yields the DynamoDB table resource."""
    yield get_table()


def ensure_table_exists():
    """Create the single-table layout with required GSIs if it doesn't exist."""
    client = get_dynamodb().meta.client
    try:
        client.describe_table(TableName=TABLE_NAME)
        return
    except ClientError as exc:
        if exc.response["Error"]["Code"] != "ResourceNotFoundException":
            raise

    client.create_table(
        TableName=TABLE_NAME,
        BillingMode="PAY_PER_REQUEST",
        AttributeDefinitions=[
            {"AttributeName": "PK", "AttributeType": "S"},
            {"AttributeName": "SK", "AttributeType": "S"},
            {"AttributeName": "email_lookup", "AttributeType": "S"},
            {"AttributeName": "entity_type", "AttributeType": "S"},
            {"AttributeName": "created_at", "AttributeType": "S"},
        ],
        KeySchema=[
            {"AttributeName": "PK", "KeyType": "HASH"},
            {"AttributeName": "SK", "KeyType": "RANGE"},
        ],
        GlobalSecondaryIndexes=[
            {
                "IndexName": EMAIL_INDEX,
                "KeySchema": [{"AttributeName": "email_lookup", "KeyType": "HASH"}],
                "Projection": {"ProjectionType": "ALL"},
            },
            {
                "IndexName": TYPE_INDEX,
                "KeySchema": [
                    {"AttributeName": "entity_type", "KeyType": "HASH"},
                    {"AttributeName": "created_at", "KeyType": "RANGE"},
                ],
                "Projection": {"ProjectionType": "ALL"},
            },
        ],
    )
    client.get_waiter("table_exists").wait(TableName=TABLE_NAME)
