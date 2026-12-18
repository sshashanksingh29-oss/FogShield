"""S3 presigned upload/download and SNS email alert integrations with local stubs."""

from __future__ import annotations

import logging
import uuid
from pathlib import Path
from typing import Any

import boto3

from src.common.config import get_settings

logger = logging.getLogger(__name__)
ALLOWED_IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp"}


class LocalStorageAlertService:
    """Local filesystem storage and console alert logger for offline development."""

    def __init__(self, uploads_dir: Path) -> None:
        self.uploads_dir = uploads_dir
        self.uploads_dir.mkdir(parents=True, exist_ok=True)
        self.sent_alerts: list[dict[str, Any]] = []

    def create_upload_url(self, content_type: str) -> dict[str, str]:
        if content_type not in ALLOWED_IMAGE_TYPES:
            raise ValueError("Unsupported image content type. Use JPEG, PNG, or WebP.")
        ext = content_type.split("/")[-1].replace("jpeg", "jpg")
        key = f"hazards/{uuid.uuid4()}.{ext}"
        return {
            "imageKey": key,
            "uploadUrl": f"/api/local-uploads/{key}",
            "method": "PUT",
        }

    def create_view_url(self, image_key: str | None) -> str | None:
        if not image_key:
            return None
        return f"/api/local-uploads/{image_key}"

    def subscribe_email(self, email: str) -> str:
        logger.info("[LOCAL SNS MOCK] Subscribed %s to FogShield alerts.", email)
        return f"local-sub:{email}"

    def publish_fog_alert(self, subject: str, message: str) -> None:
        logger.info("[LOCAL SNS MOCK] %s -> %s", subject, message)
        self.sent_alerts.append({"subject": subject, "message": message})


class AwsStorageAlertService:
    """Live AWS S3 presigned URL and Amazon SNS email publisher."""

    def __init__(self) -> None:
        settings = get_settings()
        self.bucket = settings.hazards_bucket
        self.topic_arn = settings.alerts_sns_topic_arn
        self.s3 = boto3.client("s3", region_name=settings.aws_region)
        self.sns = boto3.client("sns", region_name=settings.aws_region)

    def create_upload_url(self, content_type: str) -> dict[str, str]:
        if content_type not in ALLOWED_IMAGE_TYPES:
            raise ValueError("Unsupported image content type. Use JPEG, PNG, or WebP.")
        ext = content_type.split("/")[-1].replace("jpeg", "jpg")
        key = f"hazards/{uuid.uuid4()}.{ext}"
        url = self.s3.generate_presigned_url(
            ClientMethod="put_object",
            Params={
                "Bucket": self.bucket,
                "Key": key,
                "ContentType": content_type,
            },
            ExpiresIn=300,
        )
        return {"imageKey": key, "uploadUrl": url, "method": "PUT"}

    def create_view_url(self, image_key: str | None) -> str | None:
        if not image_key or not self.bucket:
            return None
        return self.s3.generate_presigned_url(
            ClientMethod="get_object",
            Params={"Bucket": self.bucket, "Key": image_key},
            ExpiresIn=900,
        )

    def subscribe_email(self, email: str) -> str:
        resp = self.sns.subscribe(
            TopicArn=self.topic_arn,
            Protocol="email",
            Endpoint=email,
            ReturnSubscriptionArn=True,
        )
        return str(resp.get("SubscriptionArn", "pending confirmation"))

    def publish_fog_alert(self, subject: str, message: str) -> None:
        self.sns.publish(
            TopicArn=self.topic_arn,
            Subject=subject[:100],
            Message=message,
        )


def get_storage_alert_service() -> LocalStorageAlertService | AwsStorageAlertService:
    settings = get_settings()
    if settings.is_local:
        return LocalStorageAlertService(settings.local_uploads_dir)
    return AwsStorageAlertService()
