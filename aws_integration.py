"""AWS integration module for Raha-AI.

Genuine AWS capabilities implemented:
1. Amazon Bedrock (`bedrock-runtime` Converse API) for Ask Raha generative AI
   responses when valid AWS credentials and model access are configured.
2. AWS STS (`GetCallerIdentity`) live connection check — never claims AWS is
   active without an actual verified API call.
3. Optional Amazon S3 export for uploading a user's packing checklist with
   server-side encryption (AES256) when `AWS_S3_BUCKET` is configured.
4. Optional AWS API Gateway call helper for invoking the companion serverless
   Lambda handler (`lambda_handler.py`).

Security rules:
- Never hardcode AWS access keys or secret keys.
- Use standard AWS credential provider chain (IAM Role, AWS SSO/profile, or
  environment variables).
- Sanitize all error messages before returning them to the UI.
"""

from __future__ import annotations

import datetime as dt
import os
from typing import Any

import requests

from config import REQUEST_TIMEOUT_SECONDS, get_config
from privacy import sanitize_error_message

try:
    import boto3
    from botocore.config import Config as BotoConfig
    from botocore.exceptions import (
        BotoCoreError,
        ClientError,
        EndpointConnectionError,
        NoCredentialsError,
        PartialCredentialsError,
    )

    BOTO3_AVAILABLE = True
except ImportError:
    boto3 = None  # type: ignore[assignment]
    BotoConfig = None  # type: ignore[assignment,misc]
    BotoCoreError = Exception  # type: ignore[assignment,misc]
    ClientError = Exception  # type: ignore[assignment,misc]
    EndpointConnectionError = Exception  # type: ignore[assignment,misc]
    NoCredentialsError = Exception  # type: ignore[assignment,misc]
    PartialCredentialsError = Exception  # type: ignore[assignment,misc]
    BOTO3_AVAILABLE = False


def _boto_config() -> Any:
    """Create a conservative timeout/retry config for AWS SDK calls."""
    if not BotoConfig:
        return None
    return BotoConfig(
        connect_timeout=5,
        read_timeout=15,
        retries={"max_attempts": 2, "mode": "standard"},
    )


def verify_aws_identity() -> dict[str, Any]:
    """Verify live AWS credentials via STS GetCallerIdentity.

    Does NOT expose full account numbers or secret keys. Returns an honest
    status dict explaining whether AWS is actually reachable and authenticated.
    """
    cfg = get_config()
    if not BOTO3_AVAILABLE:
        return {
            "connected": False,
            "region": cfg.aws_region,
            "model_id": cfg.bedrock_model_id,
            "s3_configured": cfg.s3_bucket_configured,
            "status_label": "boto3 Not Installed",
            "message": "Install `boto3` from requirements.txt to enable AWS integration.",
        }

    try:
        sts = boto3.client("sts", region_name=cfg.aws_region, config=_boto_config())
        identity = sts.get_caller_identity()
        account_id = str(identity.get("Account", ""))
        masked_account = f"****{account_id[-4:]}" if len(account_id) >= 4 else "verified"
        arn = str(identity.get("Arn", ""))
        principal_type = arn.split(":")[5].split("/")[0] if ":" in arn else "principal"
        return {
            "connected": True,
            "region": cfg.aws_region,
            "model_id": cfg.bedrock_model_id,
            "s3_configured": cfg.s3_bucket_configured,
            "account_hint": masked_account,
            "principal_type": principal_type,
            "status_label": "AWS Credentials Verified (STS)",
            "message": f"Authenticated to AWS region {cfg.aws_region} ({principal_type}, account {masked_account}). Note: Bedrock model access must still be enabled in your account.",
        }
    except (NoCredentialsError, PartialCredentialsError):
        return {
            "connected": False,
            "region": cfg.aws_region,
            "model_id": cfg.bedrock_model_id,
            "s3_configured": cfg.s3_bucket_configured,
            "status_label": "AWS Credentials Not Configured",
            "message": "No AWS credentials detected in this environment. Configure an IAM Role, `aws configure`, or environment variables (`AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_REGION`).",
        }
    except EndpointConnectionError:
        return {
            "connected": False,
            "region": cfg.aws_region,
            "model_id": cfg.bedrock_model_id,
            "s3_configured": cfg.s3_bucket_configured,
            "status_label": "AWS Endpoint Unreachable",
            "message": "Could not reach AWS STS endpoint (check network/internet access and region).",
        }
    except ClientError as exc:
        code = exc.response.get("Error", {}).get("Code", "ClientError")
        return {
            "connected": False,
            "region": cfg.aws_region,
            "model_id": cfg.bedrock_model_id,
            "s3_configured": cfg.s3_bucket_configured,
            "status_label": f"AWS Auth Error ({code})",
            "message": sanitize_error_message(f"AWS STS rejected the request ({code})."),
        }
    except BotoCoreError as exc:
        return {
            "connected": False,
            "region": cfg.aws_region,
            "model_id": cfg.bedrock_model_id,
            "s3_configured": cfg.s3_bucket_configured,
            "status_label": "AWS Connection Error",
            "message": sanitize_error_message(f"Unable to verify AWS identity: {exc}"),
        }


def invoke_bedrock_chat(
    user_message: str,
    system_prompt: str,
    history: list[dict[str, str]] | None = None,
    max_tokens: int = 450,
    temperature: float = 0.4,
) -> dict[str, Any]:
    """Invoke Amazon Bedrock Converse API for Ask Raha.

    Returns:
        {
            "ok": bool,
            "text": str,
            "model_id": str,
            "error": str,
        }
    """
    cfg = get_config()
    if not BOTO3_AVAILABLE:
        return {
            "ok": False,
            "text": "",
            "model_id": cfg.bedrock_model_id,
            "error": "boto3 package is not installed.",
        }

    if not cfg.aws_credentials_env_present:
        # Still try default boto3 chain (e.g. EC2/ECS IAM role or ~/.aws/credentials)
        # only if boto3 session actually resolves credentials quickly.
        try:
            session = boto3.Session()
            if session.get_credentials() is None:
                return {
                    "ok": False,
                    "text": "",
                    "model_id": cfg.bedrock_model_id,
                    "error": "No AWS credentials configured.",
                }
        except Exception:
            return {
                "ok": False,
                "text": "",
                "model_id": cfg.bedrock_model_id,
                "error": "AWS credential chain unavailable.",
            }

    messages: list[dict[str, Any]] = []
    if history:
        # Keep only the most recent 6 turns to minimize data sent and cost
        for turn in history[-6:]:
            role = turn.get("role")
            content = (turn.get("content") or "").strip()
            if role in {"user", "assistant"} and content:
                messages.append({"role": role, "content": [{"text": content}]})

    messages.append({"role": "user", "content": [{"text": user_message.strip()}]})

    # Ensure conversation alternates cleanly starting with user for Bedrock Converse
    while messages and messages[0]["role"] != "user":
        messages.pop(0)

    try:
        client = boto3.client(
            "bedrock-runtime",
            region_name=cfg.aws_region,
            config=_boto_config(),
        )
        response = client.converse(
            modelId=cfg.bedrock_model_id,
            system=[{"text": system_prompt}],
            messages=messages,
            inferenceConfig={
                "maxTokens": max_tokens,
                "temperature": temperature,
            },
        )
        content_blocks = response.get("output", {}).get("message", {}).get("content", [])
        text_parts = [block.get("text", "") for block in content_blocks if "text" in block]
        reply = "\n".join(part for part in text_parts if part).strip()
        if not reply:
            return {
                "ok": False,
                "text": "",
                "model_id": cfg.bedrock_model_id,
                "error": "Bedrock returned an empty response.",
            }
        return {
            "ok": True,
            "text": reply,
            "model_id": cfg.bedrock_model_id,
            "error": "",
        }
    except (NoCredentialsError, PartialCredentialsError):
        return {
            "ok": False,
            "text": "",
            "model_id": cfg.bedrock_model_id,
            "error": "AWS credentials are missing or incomplete.",
        }
    except ClientError as exc:
        code = exc.response.get("Error", {}).get("Code", "ClientError")
        return {
            "ok": False,
            "text": "",
            "model_id": cfg.bedrock_model_id,
            "error": sanitize_error_message(
                f"Amazon Bedrock error ({code}). Check model access in region {cfg.aws_region}."
            ),
        }
    except (EndpointConnectionError, BotoCoreError) as exc:
        return {
            "ok": False,
            "text": "",
            "model_id": cfg.bedrock_model_id,
            "error": sanitize_error_message(f"Could not connect to Amazon Bedrock: {exc}"),
        }


def upload_checklist_to_s3(markdown_content: str, destination_slug: str) -> dict[str, Any]:
    """Upload an exported packing checklist to a configured private S3 bucket."""
    cfg = get_config()
    bucket = os.getenv("AWS_S3_BUCKET", "").strip()
    if not bucket:
        return {
            "ok": False,
            "error": "AWS_S3_BUCKET is not configured in environment variables.",
        }
    if not BOTO3_AVAILABLE:
        return {
            "ok": False,
            "error": "boto3 package is not installed.",
        }

    safe_slug = "".join(ch if ch.isalnum() else "-" for ch in destination_slug.lower()).strip("-") or "trip"
    timestamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    object_key = f"raha-ai-checklists/{safe_slug}-{timestamp}.md"

    try:
        s3 = boto3.client("s3", region_name=cfg.aws_region, config=_boto_config())
        s3.put_object(
            Bucket=bucket,
            Key=object_key,
            Body=markdown_content.encode("utf-8"),
            ContentType="text/markdown; charset=utf-8",
            ServerSideEncryption="AES256",
        )
        return {
            "ok": True,
            "bucket": bucket,
            "key": object_key,
            "error": "",
        }
    except (NoCredentialsError, PartialCredentialsError):
        return {"ok": False, "error": "AWS credentials are not configured."}
    except ClientError as exc:
        code = exc.response.get("Error", {}).get("Code", "ClientError")
        return {
            "ok": False,
            "error": sanitize_error_message(f"S3 upload failed ({code})."),
        }
    except BotoCoreError as exc:
        return {
            "ok": False,
            "error": sanitize_error_message(f"S3 connection error: {exc}"),
        }


def call_api_gateway_plan(payload: dict[str, Any]) -> dict[str, Any]:
    """Optional helper to invoke a deployed AWS API Gateway + Lambda endpoint."""
    url = os.getenv("RAHA_API_GATEWAY_URL", "").strip()
    if not url:
        return {"ok": False, "error": "RAHA_API_GATEWAY_URL is not configured."}
    try:
        resp = requests.post(url, json=payload, timeout=REQUEST_TIMEOUT_SECONDS)
        if resp.status_code != 200:
            return {
                "ok": False,
                "error": sanitize_error_message(f"API Gateway returned HTTP {resp.status_code}."),
            }
        return {"ok": True, "data": resp.json(), "error": ""}
    except requests.RequestException as exc:
        return {
            "ok": False,
            "error": sanitize_error_message(f"API Gateway request failed: {exc}"),
        }


def get_aws_architecture_summary() -> list[dict[str, str]]:
    """Honest overview of each AWS service used or optional in Raha-AI."""
    return [
        {
            "service": "Amazon Bedrock (Primary AI)",
            "purpose": "Powers generative conversational replies in Ask Raha via the unified `converse` API.",
            "status_note": "Implemented in `aws_integration.py` — activates automatically when AWS credentials & model access are enabled; otherwise uses the clearly labeled local fallback.",
        },
        {
            "service": "AWS Lambda + API Gateway (Serverless Backend)",
            "purpose": "Optional serverless endpoint (`lambda_handler.py`) for generating winter plans without running Streamlit compute for business logic.",
            "status_note": "Handler code included & unit-testable locally; requires deploying to your AWS account with an IAM execution role.",
        },
        {
            "service": "Amazon S3 (Optional Encrypted Storage)",
            "purpose": "User-initiated export of generated packing checklists (AES-256 server-side encryption, private bucket).",
            "status_note": "Implemented in `aws_integration.py`; stays disabled unless `AWS_S3_BUCKET` is configured.",
        },
        {
            "service": "Amazon DynamoDB (Deliberately Optional / Off by Default)",
            "purpose": "Not provisioned by default because Raha-AI minimizes data collection and keeps preferences in temporary session memory.",
            "status_note": "Avoids unnecessary storage of user data and unnecessary AWS charges.",
        },
    ]
