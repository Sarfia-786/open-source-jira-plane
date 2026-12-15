from pathlib import PurePosixPath
from urllib.parse import urlsplit

from django.conf import settings
from django.core.files.storage import storages
from django.urls import reverse
from storages.backends.s3 import S3Storage


class AssetStorage(S3Storage):
    def url(self, name):
        # The editor and profile fields persist this URL. Never store a signature.
        return settings.WEB_URL + reverse(
            "asset-download", kwargs={"key": name}
        )


# Uploaded content types are supplied by the client. Serve active content as
# downloads, especially when MinIO shares an origin with the application.
IMAGE_TYPES = {
    ".avif": "image/avif",
    ".gif": "image/gif",
    ".jpeg": "image/jpeg",
    ".jpg": "image/jpeg",
    ".png": "image/png",
    ".svg": "image/svg+xml",
    ".webp": "image/webp",
}


def browser_download_url(signed_url):
    if not settings.USE_MINIO:
        return signed_url
    # Keep the exact escaped path and SigV4 query. The proxy restores the
    # internal storage Host before MinIO validates the signature.
    public = urlsplit(settings.WEB_URL)
    return urlsplit(signed_url)._replace(
        scheme=public.scheme, netloc=public.netloc
    ).geturl()


def signed_download_url(key, method="GET"):
    image_type = IMAGE_TYPES.get(PurePosixPath(key).suffix.lower())
    # Keep SVG avatars usable as image sources but force a download when
    # navigated to directly, where SVG can otherwise execute scripts.
    inline = image_type and image_type != "image/svg+xml"
    signed_url = storages["downloads"].url(
        key,
        parameters={
            "ResponseContentType": image_type or "application/octet-stream",
            "ResponseContentDisposition": (
                "inline" if inline else "attachment"
            ),
            "ResponseCacheControl": "private, no-store",
        },
        http_method=method,
    )
    return browser_download_url(signed_url)
