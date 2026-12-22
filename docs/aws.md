# AWS deployment decision · Phase 12A

**Design and local checks only.** No account, domain, infrastructure, image publication or public service is required. [Operations and release gates](aws-operations.md) cover the proposed experiment. [Phase 11 evidence](image-review.md) is local.

## Decision

Use **one temporary EC2 t3a.small in Ireland**, with an encrypted 20 GiB root volume and the existing synthetic Compose stack. Build off-host. Two GiB leaves room above the observed local post-browser sample, but that sample is neither a peak nor an EC2 sizing test. Test memory pressure and CPU credits before opening traffic. Standard CPU credits trade sustained burst performance for avoiding surplus credit charges.

Ireland offers [T3a](https://docs.aws.amazon.com/ec2/latest/instancetypes/ec2-instance-regions.html), an EU location and an x86 path matching the reviewed images. Spain is geographically closer to the owner, Frankfurt is another EU alternative. Compare actual latency, account restrictions, capacity and regional quotes before committing. No latency or price advantage is assumed.

~~~mermaid
flowchart LR
  Browser -->|approved HTTPS only| SG[Security group]
  SG --> TLS[Edge Nginx]
  subgraph EC2[Single EC2 host in one public subnet]
    TLS -->|entry network| Web[SPA and Nginx]
    Web -->|internal HTTP| API[FastAPI and MA28]
    API -->|reader| DB[(PostgreSQL 16)]
    Init[Migration then synthetic seed] -->|separate roles| DB
    DB --> Disk[Docker volume on encrypted gp3]
  end
  Operator -->|IAM and MFA| SSM[Session Manager]
  EC2 -->|outbound TLS| SSM
  EC2 -->|pull only| ECR[Private ECR]
  Alarm[CloudWatch alarms] --> SNS[Verified email]
  EC2 -->|transition alerts| SNS
  Budget[Account budget] --> Email[Billing email]
~~~

| Option | Operations, availability and recovery | Security, compatibility and learning value |
|---|---|---|
| EC2 + Compose | Vertical scaling, one failure domain. Patch host, rotate certs, restore by reseeding or logical dump. Short scheduled demos. | No inbound admin port, narrowly scoped role and explicit VPC. Reuses all three images. Demonstrates IAM, recovery and release control. |
| Lightsail Linux IPv4 | Simple predictable bundle. Single VM, manual maintenance and snapshot recovery. Better monthly fit for continuous use. | Compose fits. [Default firewall](https://docs.aws.amazon.com/lightsail/latest/userguide/understanding-firewall-and-port-mappings-in-amazon-lightsail.html) and key access require extra care at creation. Less control over instance identity and network boundaries. |
| ECS Fargate + RDS PostgreSQL | Higher fixed floor. Managed scheduling and backups. A single task and Single-AZ database still have downtime. Scale to multiple AZs. | Per-task IAM, ALB, separate migrations and database security groups. Requires changing the current DB hostname allowlist, TLS trust and secret delivery. Valuable when uptime and independent scaling justify the migration. |

For a durable service, move to private tasks in two AZs, ALB with managed certificates, RDS Multi-AZ with point-in-time recovery, identity and authorization by dataset, managed secrets, centralized logs with retention and tested restore objectives. Price NAT or endpoints first. Consider S3 for restricted backups. Avoid an idle NAT gateway, hosted zone, load balancer or paid analytics in this trial.

## Cost model

Run `python infrastructure/aws/costs.py`. USD before tax, 730-hour planning month. Columns use **2 GB or 200 GB of total egress per experiment**, even for 24 hours. Short estimates assume prompt removal, proportional storage and monitoring, and no calendar rollover. Rounding, billing minima, retained artifacts and prior account usage can change the invoice.

| Architecture | 24h low / high | 168h low / high | 730h low / high |
|---|---:|---:|---:|
| EC2 | 0.93 / 20.73 | 5.31 / 25.11 | 22.41 / 42.21 |
| Lightsail | 0.39 / 0.39 | 2.76 / 2.76 | 12 / 12 |
| Fargate + RDS | 3.00 / 22.80 | 19.81 / 39.61 | 85.43 / 105.23 |

**These are sensitivity estimates.** The dynamic regional rate cards were not fully retrievable. The following distinction matters for approval.

- Published inputs reviewed for this design include [public IPv4](https://aws.amazon.com/vpc/pricing/) at USD 0.005/hour, [private ECR](https://aws.amazon.com/ecr/pricing/) at USD 0.10/GB-month and the [Lightsail](https://aws.amazon.com/lightsail/pricing/) USD 12 Linux plan with 2 GB RAM, 60 GB SSD and 3 TB transfer. Its short estimates use 12/730 as a proxy for the [actual hourly tariff and monthly cap](https://aws.amazon.com/lightsail/faq/).
- Planning allowances **pending an Ireland quote** for [EC2](https://aws.amazon.com/ec2/instance-types/t3/) are USD 0.022/hour for compute, 20 × 0.10/month for [gp3](https://aws.amazon.com/ebs/pricing/), 2 GB-month of registry storage, one IPv4 and USD 0.30/month for two basic alarms and light messaging. No paid custom metrics or log ingestion assumed. Volume use and registry retention need measurement.
- Alternative allowances in USD/hour for [Fargate](https://aws.amazon.com/fargate/pricing/) are 0.5 vCPU × 0.05 + 1 GB × 0.006 for one Linux task, [RDS](https://aws.amazon.com/rds/postgresql/pricing/) 0.025 for a small burstable Single-AZ instance, [ALB](https://aws.amazon.com/elasticloadbalancing/pricing/) 0.03 + 0.01 capacity allowance, three IPv4 addresses for a two-zone ALB and one task restricted to ALB ingress. Add 20 × 0.15 database storage, 2 × 0.10 ECR and 1 for monitoring/secret usage per month. No NAT in this comparison. Cross-AZ, backup overages, peak LCU and log costs could increase it.
- Egress stress allowance 0.10/GB outside the bundle. Assume the [shared 100 GB allowance](https://aws.amazon.com/ec2/pricing/on-demand/) is already consumed. No credits or promotional Free Tier. Unknown requests, large downloads and abuse can exceed the high case.
- Use an existing delegated name and operator-provided certificate. No purchase assumed. Optional [Route 53](https://aws.amazon.com/route53/pricing/) adds USD 0.50/month for a first standard zone and 0.40/million standard queries at initial rates, plus registration. No retained AWS backups, Secrets Manager, extra keys or paid support assumed. A private operator-held backup and synthetic rebuild are sufficient for this disposable trial.
- Base charges exclude FX and VAT. For illustration only, at 0.90 EUR/USD with the [Spanish general rate of 21%](https://sede.agenciatributaria.gob.es/Sede/iva/calculo-iva-repercutido-clientes/tipos-impositivos-iva.html) if applicable, multiply by 1.089. Low monthly totals become EUR 24.40, 13.07 and 93.03 respectively. Check the actual invoice jurisdiction and exchange rate. Prefer one week or less on EC2. Reconsider Lightsail if continuous service under EUR 20 becomes mandatory.

Before 12B, archive a dated [calculator](https://calculator.aws/) estimate or [regional price list](https://docs.aws.amazon.com/awsaccountbilling/latest/aboutv2/using-the-aws-price-list-bulk-api-fetching-price-list-files-manually.html) and obtain separate owner approval for account, services, hours, maximum spend including tax and cleanup date. Set a calendar stop reminder. Use an isolated account. [Budget notifications](https://aws.amazon.com/aws-cost-management/aws-budgets/pricing/) cover the whole account. At 50% inspect usage, 80% close traffic and review, 100% or forecast breach escalate and execute only approved cleanup. Forecast may lack history. [Billing is delayed](https://docs.aws.amazon.com/cost-management/latest/userguide/budgets-managing-costs.html). **Budgets is not a spending cap.** Check billing daily, using Cost Explorer if already enabled. No automated billing actions.

## Public boundary

[UCI Online Retail](https://archive.ics.uci.edu/dataset/352/online+retail) by Daqing Chen, DOI 10.24432/C5BW33, is [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Sharing adaptations requires credit, license reference and change disclosure. Privacy review remains separate. Only the two synthetic products may be served. Never upload historical files, customer records, local archives or the UCI overlay. Historical gross bookings, stored forecast studies and simulated inventory have distinct provenance. MA28 remains unchanged. Advice is informational and creates no purchase order.

The TLS edge uses the reviewed web image, exact SNI and Host, an explicit path list, 8 KiB bodies, bounded timeouts, HSTS and per-IP limits. It checks Origin before translating to the internal loopback authority. Existing FastAPI checks stay active. No wildcard CORS. Allow anonymous dashboard reads and readiness only, plus stateless JSON advice from the same origin. Origin is forgeable outside browsers. IP limits cannot stop distributed abuse. Interactive docs and schema remain private, the dashboard docs link redirects to repository documentation. No admin HTTP routes. Require authenticated operators through SSM for changes. Reject any proposal to expose historical data without a separate identity, license and privacy review.

The host can pull only its three repositories and publish to its alarm topic. Token and session channel operations require broad resource scope. Keep containers away from metadata with IMDSv2 and hop limit one, verify this in 12B. Egress TCP 443 still permits external destinations. No host socket in containers. Host compromise can access local secrets. Scope operator sessions by resource tags, MFA, approved session document and duration. Disable generic port forwarding for visitors. Audit privileged access before opening traffic.
