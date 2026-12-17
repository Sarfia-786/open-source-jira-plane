import json

from botocore.exceptions import BotoCoreError, ClientError
from django.conf import settings
from django.core.files.storage import default_storage
from django.core.management.base import BaseCommand, CommandError


def as_list(value):
    return value if isinstance(value, list) else [value]


def remove_public_downloads(client, bucket):
    """Remove legacy Plane and 'mc anonymous set download' grants only."""
    try:
        policy = json.loads(client.get_bucket_policy(Bucket=bucket)["Policy"])
    except ClientError as exc:
        if exc.response["Error"]["Code"] == "NoSuchBucketPolicy":
            return
        raise

    arn = f"arn:aws:s3:::{bucket}"
    statements = as_list(policy["Statement"])
    keep = []
    for statement in statements:
        principal = statement.get("Principal")
        identities = (
            principal.get("AWS") if isinstance(principal, dict) else principal
        )
        if statement["Effect"] != "Allow" or (
            "*" not in as_list(identities) and "NotPrincipal" not in statement
        ):
            keep.append(statement)
            continue

        # Don't silently overwrite custom policies or drop named principals.
        if (
            statement.get("Condition")
            or principal not in ("*", {"AWS": "*"}, {"AWS": ["*"]})
            or not set(as_list(statement.get("Action"))).issubset(
                {"s3:GetObject", "s3:GetBucketLocation", "s3:ListBucket"}
            )
            or not set(as_list(statement.get("Resource"))).issubset(
                {arn, arn + "/*"}
            )
        ):
            raise CommandError(
                f"Review custom public grants on '{bucket}' before starting Plane."
            )

    if len(keep) == len(statements):
        return
    if keep:
        policy["Statement"] = keep
        client.put_bucket_policy(Bucket=bucket, Policy=json.dumps(policy))
    else:
        client.delete_bucket_policy(Bucket=bucket)


class Command(BaseCommand):
    help = "Create a private storage bucket or secure an existing Plane bucket"

    def handle(self, *args, **options):
        bucket = settings.AWS_STORAGE_BUCKET_NAME
        try:
            client = default_storage.connection.meta.client
            try:
                client.head_bucket(Bucket=bucket)
            except ClientError as exc:
                if exc.response["Error"]["Code"] not in (
                    "404",
                    "NoSuchBucket",
                ):
                    raise
                params = {"Bucket": bucket}
                if settings.AWS_REGION != "us-east-1":
                    params["CreateBucketConfiguration"] = {
                        "LocationConstraint": settings.AWS_REGION
                    }
                client.create_bucket(**params)

            if not settings.USE_MINIO:
                # Ignore public ACLs left on older S3 objects, too. MinIO
                # controls anonymous access through the bucket policy instead.
                client.put_public_access_block(
                    Bucket=bucket,
                    PublicAccessBlockConfiguration={
                        "BlockPublicAcls": True,
                        "IgnorePublicAcls": True,
                        "BlockPublicPolicy": True,
                        "RestrictPublicBuckets": True,
                    },
                )
            remove_public_downloads(client, bucket)
        except (BotoCoreError, ClientError) as exc:
            raise CommandError(
                f"Cannot secure bucket '{bucket}': {exc}"
            ) from exc

        self.stdout.write(
            self.style.SUCCESS(f"Private bucket '{bucket}' is ready.")
        )
