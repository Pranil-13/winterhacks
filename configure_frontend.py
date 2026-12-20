#!/usr/bin/env python3
"""Generate Amplify Gen 2 outputs and Vite API configuration from a deployed SAM stack."""
from __future__ import annotations
import json
import pathlib
import subprocess
import sys

stack = sys.argv[1] if len(sys.argv) > 1 else "winterdrop"
region = sys.argv[2] if len(sys.argv) > 2 else "ap-south-1"
root = pathlib.Path(__file__).resolve().parent

command = [
    "aws", "cloudformation", "describe-stacks",
    "--stack-name", stack,
    "--region", region,
    "--query", "Stacks[0].Outputs",
    "--output", "json",
]
try:
    raw = subprocess.check_output(command, text=True, stderr=subprocess.STDOUT)
except FileNotFoundError as exc:
    raise SystemExit("AWS CLI was not found. Install AWS CLI v2 and reopen PowerShell.") from exc
except subprocess.CalledProcessError as exc:
    raise SystemExit(
        "Could not read CloudFormation outputs. Check AWS credentials, region and stack name.\n"
        + exc.output
    ) from exc

try:
    stack_outputs = json.loads(raw)
except json.JSONDecodeError as exc:
    raise SystemExit("AWS CLI returned invalid JSON for CloudFormation outputs.") from exc
outputs = {item["OutputKey"]: item["OutputValue"] for item in stack_outputs or []}
required = ["ApiUrl", "UserPoolId", "UserPoolClientId"]
missing = [key for key in required if not outputs.get(key)]
if missing:
    raise SystemExit("Missing CloudFormation outputs: " + ", ".join(missing))

# Important: Amplify.configure(outputs) consumes the Amplify Gen 2 output-file
# schema (version + lowercase snake_case keys). Do not use Auth.Cognito here;
# that is the separate ResourcesConfig shape for direct programmatic config.
config = {
    "version": "1",
    "auth": {
        "aws_region": region,
        "user_pool_id": outputs["UserPoolId"],
        "user_pool_client_id": outputs["UserPoolClientId"],
        "username_attributes": ["email"],
        "standard_required_attributes": ["email"],
        "user_verification_types": ["email"],
        "password_policy": {
            "min_length": 10,
            "require_lowercase": True,
            "require_numbers": True,
            "require_symbols": False,
            "require_uppercase": True,
        },
    },
}

frontend = root / "frontend"
(frontend / "src" / "amplify_outputs.json").write_text(
    json.dumps(config, indent=2) + "\n", encoding="utf-8"
)
(frontend / ".env.local").write_text(
    "VITE_API_URL=" + outputs["ApiUrl"].rstrip("/") + "\n", encoding="utf-8"
)

# Validate the exact artifact consumed by main.tsx before reporting success.
written = json.loads((frontend / "src" / "amplify_outputs.json").read_text(encoding="utf-8"))
auth = written.get("auth", {})
if written.get("version") != "1" or not all(auth.get(k) for k in ("aws_region", "user_pool_id", "user_pool_client_id")):
    raise SystemExit("Generated Amplify config failed its required-field check.")

print("Frontend configuration generated and validated:")
print("  Region:", region)
print("  Cognito User Pool:", outputs["UserPoolId"])
print("  Cognito App Client:", outputs["UserPoolClientId"])
print("  API URL:", outputs["ApiUrl"])
print(r"Next: run .\deploy_frontend_windows.ps1 to rebuild, upload, and invalidate CloudFront.")
