import boto3
from botocore.client import Config
from django.conf import settings


def upload_archive(archive, key):
    endpoint = settings.AWS_S3_ENDPOINT_URL if settings.USE_MINIO else None
    client = boto3.client(
        "s3",
        endpoint_url=endpoint,
        region_name=settings.AWS_REGION or None,
        aws_access_key_id=settings.AWS_ACCESS_KEY_ID,
        aws_secret_access_key=settings.AWS_SECRET_ACCESS_KEY,
        config=Config(signature_version="s3v4"),
    )
    bucket = settings.AWS_STORAGE_BUCKET_NAME
    client.upload_fileobj(
        archive, bucket, key, ExtraArgs={"ContentType": "application/zip"}
    )
    url = client.generate_presigned_url(
        "get_object", Params={"Bucket": bucket, "Key": key}, ExpiresIn=7 * 24 * 60 * 60
    )
    if endpoint:
        # The bucket proxy forwards the original path and restores the MinIO Host header.
        url = url.replace(
            f"{endpoint.rstrip('/')}/{bucket}/",
            f"{settings.AWS_S3_URL_PROTOCOL}//{settings.AWS_S3_CUSTOM_DOMAIN}/",
            1,
        )
    return url
