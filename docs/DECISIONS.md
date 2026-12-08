\# Open Shelf — Design Decisions



\## Security



All application and database EC2 instances are private.

Security groups restrict traffic between the application tiers.

Session Manager provides administration without opening SSH.



Cognito handles registration, email verification, and login.

The backend validates access-token signatures, issuer, expiration,

client ID, and token type before allowing reading-list access.

Each user's list is associated with the verified Cognito user ID.



SQL queries use parameters. Database credentials are retrieved from

Secrets Manager through instance IAM roles. Database connections and

replication use TLS. Browser traffic uses HTTPS to CloudFront;

internal web-tier connections currently use HTTP.



\## Cost



I stayed on the AWS Free account plan and monitored credit usage.

I used small EC2 instances and seven-day CloudWatch log retention.

The billing alarm uses a confirmed SNS email subscription, and I

tested email delivery.



The alert does not stop spending or credit consumption. Unused

resources will be removed after grading and required backups.



\## Availability



Frontend and backend instances run across two Availability Zones.

The public and internal load balancers route traffic to healthy

targets. I tested stopping one frontend and one backend separately

and confirmed that public search remained available.



PostgreSQL uses asynchronous streaming replication across both AZs.

Following the database failover test, the primary is in us-east-1b

and the rebuilt standby is in us-east-1a.



\## Scaling and Recovery



I demonstrated recovery rather than automatic scaling.

Auto Scaling is not configured.



Database recovery is manual: stop the old primary, promote the

standby, update the secret, restart the APIs, and rebuild replication.

This causes an interruption. Asynchronous replication can lose recent

changes during an unexpected failure.



A future improvement would be automated instance replacement and

database failover.



\## Testing



Tests covered title and author search, login/logout, email verification,

input-length rejection, a SQL-injection attempt, reading-list save/view/

remove operations, persistence, and separation between two accounts.



I also verified CloudWatch logs, SNS email delivery, frontend/backend

failover, database promotion, and restored streaming replication.



\## AI Assistance



I used Claude and ChatGPT for frontend generation, code assistance,

AWS configuration guidance, troubleshooting, and documentation drafts.

I applied the changes, ran the commands and tests, and checked the

results in my deployed AWS environment.

