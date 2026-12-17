import boto3
from botocore.client import Config
from django.conf import settings

from plane.utils.storage import browser_download_url


def upload_archive(archive, key):
    endpoint = settings.AWS_S3_ENDPOINT_URL if settings.USE_MINIO else None
    client = boto3.client(
        "s3",
        endpoint_url=endpoint,
        region_name=settings.AWS_REGION or None,
        aws_access_key_id=settings.AWS_ACCESS_KEY_ID,
        aws_secret_access_key=settings.AWS_SECRET_ACCESS_KEY,
        config=Config(signature_version="s3v4", s3={"addressing_style": "path"}),
    )
    bucket = settings.AWS_STORAGE_BUCKET_NAME
    client.upload_fileobj(
        archive, bucket, key, ExtraArgs={"ContentType": "application/zip"}
    )
    url = client.generate_presigned_url(
        "get_object", Params={"Bucket": bucket, "Key": key}, ExpiresIn=7 * 24 * 60 * 60
    )
    return browser_download_url(url)
