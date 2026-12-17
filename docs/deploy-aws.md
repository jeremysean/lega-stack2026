# Public demo on AWS

The public demo runs on one EC2 instance in the AWS Jakarta region (`ap-southeast-3`), in an AWS account used only for Lega. It serves the app and the simulator with simulated data. The engine and its stand-in frames stay off the public host (see "Known limitations" in the README). Proposed on #20, host handed over on #39.

This is the demo host. For a Transjakarta deployment the same Docker images run on TJ's own servers (plan section 3.9).

## What runs where

Every resource carries the tag `Project=lega`.

| Resource | Name | Region | Notes |
|---|---|---|---|
| EC2 instance | `lega-demo` | ap-southeast-3 | `t3.small`, Amazon Linux 2023, 20 GB encrypted gp3, standard CPU credits, IMDSv2 only |
| Elastic IP | `lega-demo` | ap-southeast-3 | Fixed address behind https://15-233-30-0.sslip.io |
| Security group | `lega-demo-web` | ap-southeast-3 | Inbound 80 and 443 only. No SSH. |
| IAM role and instance profile | `lega-demo-ec2` | global | `AmazonSSMManagedInstanceCore` only, for shell access through Systems Manager |
| Route 53 health check | `lega-demo` | global | HTTPS on `/` every 30 s, down after 3 failures |
| CloudWatch alarm | `lega-demo-down` | us-east-1 | Fires after 2 minutes down. Route 53 metrics live in us-east-1. |
| SNS topic | `lega-demo-alerts` | us-east-1 | Email for the alarm |
| Budget | `lega-monthly` | global | USD 15 a month |

Cost: about USD 0.035 an hour, about USD 6 for 12 to 19 Dec 2026.

## On the server

Everything lives in `/opt/lega`:

- `compose.yml`: the services. Today only `caddy`.
- `Caddyfile`: HTTPS with an automatic certificate for the `sslip.io` hostname, HTTP redirected to HTTPS, HSTS and `nosniff` headers.
- `site/`: the placeholder page until the app is deployed.

Shell access, with an AWS login for the Lega account:

```
aws ssm start-session --target <instance-id> --region ap-southeast-3
```

This needs the Session Manager plugin for the AWS CLI. There is no SSH key and port 22 is closed.

## Deploy the app

1. Add the app as a second service in `compose.yml`, listening on port 8000 inside the Compose network. Give it no `ports:` mapping, so only Caddy is reachable.

   ```yaml
   app:
     image: ghcr.io/jeremysean/lega-stack2026:${TAG:-latest}
     restart: unless-stopped
   ```

   CI pushes this image on every merge to `main`, tagged `latest` and with the commit SHA. While the repository is private, run `docker login ghcr.io` once on the server with a token that only has `read:packages`.
2. In `Caddyfile`, replace `root * /srv` and `file_server` with `encode zstd gzip` and `reverse_proxy app:8000`. The app sends its text files uncompressed, and `encode` shrinks the pinned page's HTML, CSS and JS from 27 KB to about 11 KB. Caddy passes Server-Sent Events through without buffering.
3. Run `docker compose pull app && docker compose up -d` in `/opt/lega`. After a `Caddyfile` change, also run `docker compose restart caddy`. To roll back, run `TAG=<full 40-character commit SHA> docker compose up -d`.
4. Point the Route 53 health check at `/api/health` once #57 merges. It returns 200 while the simulator runs and 503 after 10 s without a good tick.

## Keep readings (optional)

Without this, the app stores nothing. To keep the latest 6 hours of readings across restarts and deploys, add to the `app` service in `compose.yml`:

```yaml
    environment:
      LEGA_DB: /data/lega.db
    volumes:
      - readings:/data
```

and at the top level of the file:

```yaml
volumes:
  readings:
```

Then run `docker compose up -d`. Keep the `environment` entries the service already has. At the demo speed the file holds about 200 MB.

## Web push (optional)

The pinned page offers a notification only when the server has a VAPID key. Make one on the server and add it to `.env` in `/opt/lega`. The key is a secret and stays on the server:

```bash
echo "LEGA_VAPID_PRIVATE_KEY=$(docker compose run --rm --no-deps -T app python -m lega.push)" | sudo tee -a .env >/dev/null
```

Add it to the `app` service in `compose.yml`, next to the other `environment` entries:

```yaml
      LEGA_VAPID_PRIVATE_KEY: ${LEGA_VAPID_PRIVATE_KEY}
```

Then run `docker compose up -d`. On Android, open a pinned route in Chrome and tap "Notify me". An iPhone delivers web push only to a page added to the home screen.

## Auto-deploy and freeze

A systemd timer on the server, `lega-deploy.timer`, runs `lega-deploy.service` every minute. The service pulls `latest` and runs `docker compose up -d --remove-orphans` in `/opt/lega`. A merge to `main` goes live about 3 minutes later, after CI pushes the image. The app restarts for a few seconds, so the demo shows a 502 during each deploy.

Check it with `systemctl list-timers lega-deploy.timer` and `journalctl -u lega-deploy.service -n 20`.

Before the rehearsals and the Final, stop it so a late merge cannot change the demo:

```
sudo systemctl disable --now lega-deploy.timer
```

Turn it back on with `sudo systemctl enable --now lega-deploy.timer`. After the freeze, deploy by hand with `docker compose pull app && docker compose up -d`, or pin a build with `TAG=<full 40-character commit SHA> docker compose up -d`.

## Teardown after the Final

Delete everything once judging ends, so nothing keeps billing. Run these with an AWS login for the Lega account. The order matters: the security group and the Elastic IP can only go once the instance is gone.

```bash
export AWS_REGION=ap-southeast-3

# 1. Instance (its disk is deleted with it)
ID=$(aws ec2 describe-instances --filters Name=tag:Name,Values=lega-demo \
  Name=instance-state-name,Values=pending,running,stopping,stopped \
  --query 'Reservations[].Instances[].InstanceId' --output text)
aws ec2 terminate-instances --instance-ids $ID
aws ec2 wait instance-terminated --instance-ids $ID

# 2. Elastic IP
ALLOC=$(aws ec2 describe-addresses --filters Name=tag:Name,Values=lega-demo \
  --query 'Addresses[].AllocationId' --output text)
aws ec2 release-address --allocation-id $ALLOC

# 3. Security group
SG=$(aws ec2 describe-security-groups --filters Name=group-name,Values=lega-demo-web \
  --query 'SecurityGroups[].GroupId' --output text)
aws ec2 delete-security-group --group-id $SG

# 4. IAM role and instance profile
aws iam remove-role-from-instance-profile --instance-profile-name lega-demo-ec2 --role-name lega-demo-ec2
aws iam delete-instance-profile --instance-profile-name lega-demo-ec2
aws iam detach-role-policy --role-name lega-demo-ec2 \
  --policy-arn arn:aws:iam::aws:policy/AmazonSSMManagedInstanceCore
aws iam delete-role --role-name lega-demo-ec2

# 5. Uptime check, alarm and alert topic
HC=$(aws route53 list-health-checks \
  --query "HealthChecks[?HealthCheckConfig.FullyQualifiedDomainName=='15-233-30-0.sslip.io'].Id" --output text)
aws route53 delete-health-check --health-check-id $HC
aws cloudwatch delete-alarms --alarm-names lega-demo-down --region us-east-1
TOPIC=$(aws sns list-topics --region us-east-1 \
  --query "Topics[?ends_with(TopicArn, ':lega-demo-alerts')].TopicArn" --output text)
aws sns delete-topic --topic-arn $TOPIC --region us-east-1
```

Then check that nothing is left:

```bash
aws resourcegroupstaggingapi get-resources --tag-filters Key=Project,Values=lega --region ap-southeast-3
aws resourcegroupstaggingapi get-resources --tag-filters Key=Project,Values=lega --region us-east-1
```

Both should return an empty list. IAM roles do not show in that list, so also check that `aws iam get-role --role-name lega-demo-ec2` fails with `NoSuchEntity`. The budget costs nothing and can stay until the account is closed. Closing the account itself is done from the organization's management account.
