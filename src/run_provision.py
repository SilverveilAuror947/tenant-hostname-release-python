import argparse
import json

from tenant_provisioner import TenantRequest, client_from_environment, provision_tenant


def main() -> None:
    parser = argparse.ArgumentParser(description="Provision one developer-tools tenant hostname")
    parser.add_argument("tenant_id")
    parser.add_argument("--zone", default="dev.example.com")
    parser.add_argument("--target", default="edge.example.net")
    parser.add_argument("--bucket", required=True)
    args = parser.parse_args()
    result = provision_tenant(client_from_environment(), TenantRequest(
        args.tenant_id, args.zone, args.target, args.bucket
    ))
    print(json.dumps(result.__dict__, indent=2))


if __name__ == "__main__":
    main()
