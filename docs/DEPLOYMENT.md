\# Open Shelf — Deployment and Operations



\## Overview



Open Shelf is a three-tier digital library application deployed in AWS

us-east-1 across us-east-1a and us-east-1b.



Features:

\- Guest catalog browsing and title/author search.

\- Cognito registration, email verification, login, and logout.

\- Personal reading lists with save, view, and remove actions.

\- PostgreSQL persistence and per-user reading-list isolation.



Website:

https://d3d75snbrdu0ih.cloudfront.net/index.html



\## Current architecture



Request path:

Browser → CloudFront → public ALB → Apache frontend →

internal backend ALB → Flask/Gunicorn backend → PostgreSQL.



There are two frontend instances and two backend instances, distributed

across both Availability Zones.



Current database roles:

\- Primary: 10.20.154.64, us-east-1b.

\- Standby: 10.20.142.99, us-east-1a.

\- Asynchronous streaming replication with manual failover.



All project EC2 instances have private IP addresses and no public IPs.

Administration uses Systems Manager Session Manager.



\## Network connections



\- Browser → CloudFront: HTTPS 443.

\- CloudFront → public ALB → frontend: HTTP 80.

\- Frontend → internal backend ALB: HTTP 80.

\- Internal backend ALB → backend: HTTP 8000.

\- Backend → PostgreSQL: TLS 5432 with certificate verification.

\- Database replication: TLS 5432.

\- AWS service access: VPC endpoints and instance IAM roles.



The internal backend ALB is:

internal-open-shelf-backend-alb-1012606033.us-east-1.elb.amazonaws.com



This deployment does not provide end-to-end HTTPS across the web tiers.



\## Source and deployment locations



GitHub repository:

https://github.com/kan36-jpg/Open-shelf



Frontend source files:

index.html, login.html, register.html, styles.css, auth.js,

search.js, reading-list.js.



Frontend deployment directory:

&#x20;/var/www/html



Backend source:

&#x20;backend/app.py

&#x20;backend/token\_auth.py



Backend deployment directory:

&#x20;/opt/open-shelf-api



Private deployment bucket:

&#x20;open-shelf-kan36-frontend



Database credentials:

&#x20;Secrets Manager secret open-shelf/database



Passwords, access tokens, replication connection configuration,

and private certificate keys must not be committed to GitHub.



\## Updating the frontend



1\. Upload the reviewed frontend files to the root of the private S3 bucket

&#x20;  using the console or an authorized deployment identity.

2\. On BOTH frontend instances, use Session Manager.

3\. Back up /var/www/html before replacing files.

4\. Download each file from S3. Example:



```bash

sudo aws s3 cp s3://open-shelf-kan36-frontend/index.html /var/www/html/index.html --region us-east-1

```



Repeat for all seven frontend files.



The frontend role must have s3:GetObject permission for every deployed

file, including reading-list.js. It does not require S3 write permission.



5\. Confirm both instances have the same files.

6\. Create a CloudFront invalidation for /\* and wait for completion.

7\. Hard-refresh the browser and test search and authentication.



The Apache proxy configuration is:

&#x20;/etc/httpd/conf.d/open-shelf-api.conf



```apache

ProxyRequests Off

ProxyPass "/api/" "http://internal-open-shelf-backend-alb-1012606033.us-east-1.elb.amazonaws.com/api/" connectiontimeout=5 timeout=20

ProxyPassReverse "/api/" "http://internal-open-shelf-backend-alb-1012606033.us-east-1.elb.amazonaws.com/api/"

```



After changing Apache configuration:



```bash

sudo apachectl configtest

sudo systemctl reload httpd

```



Reload only after the configuration test passes.



\## Updating the backend



1\. Back up the existing application files.

2\. Deploy app.py and token\_auth.py to /opt/open-shelf-api on BOTH backends.

3\. Verify required dependencies:

&#x20;  Flask, boto3, psycopg2, Gunicorn, and PyJWT with RSA support.

4\. Validate Python syntax:



```bash

sudo python3 -m py\_compile /opt/open-shelf-api/app.py /opt/open-shelf-api/token\_auth.py

```



5\. Restart and check:



```bash

sudo systemctl restart open-shelf-api

sudo systemctl is-active open-shelf-api

```



6\. Test each backend locally, then test through the public website.



The systemd service is open-shelf-api.

Gunicorn listens on 0.0.0.0:8000. Security groups restrict network access.



\## Authentication configuration



Cognito user pool:

&#x20;us-east-1\_iyrfgs5G4



Public app client:

&#x20;7ujoakbhmp92j5t5fgdpdtj1e8



Callback:

&#x20;https://d3d75snbrdu0ih.cloudfront.net/login.html



Sign-out URL:

&#x20;https://d3d75snbrdu0ih.cloudfront.net/index.html



Login uses authorization code flow with PKCE and no client secret.

The frontend keeps tokens in sessionStorage.



Protected endpoints verify:

\- RS256 signature against trusted Cognito public keys.

\- Issuer, expiration, client\_id, token\_use, and user sub.



Signing keys are stored on both backends at:

&#x20;/etc/open-shelf/cognito-jwks.json



Keys are currently updated manually. When Cognito rotates signing keys,

retrieve the current JWKS from the user pool's HTTPS endpoint, deploy it

to both backends, and restart the API services.



\## API endpoints



\- GET /api/health — process health.

\- GET /api/books?q=Austen — public catalog search.

\- GET /api/reading-list — current user's saved books.

\- POST /api/reading-list/<book\_id> — save a book.

\- DELETE /api/reading-list/<book\_id> — remove a saved book.



Reading-list endpoints require an Authorization: Bearer header.

The user ID comes from the verified token, not from a request parameter.

SQL queries use parameters.



CloudFront /api/\* behavior:

\- Cache policy: CachingDisabled.

\- Origin request policy: AllViewerExceptHostHeader.

\- Allowed methods include POST and DELETE.

\- Existing ALB origin retained.



\## Database and TLS configuration



Database name: open\_shelf

Application role: open\_shelf\_api

Tables: books and reading\_list



The application role can read books and select, insert, and delete

reading-list entries.



Both backends trust the database certificates using:

&#x20;/etc/open-shelf/db-trust-bundle.crt



Connections use sslmode=verify-full.

Certificate expiration must be monitored and certificates renewed.



Secrets Manager supplies the current database host and credentials.

The API caches the secret, so restart BOTH API services after changing it.



\## Monitoring



CloudWatch log group: /open-shelf/api

Streams: per-instance access and error logs.

Retention: seven days.



Local backend logs:

&#x20;/var/log/open-shelf-api/access.log

&#x20;/var/log/open-shelf-api/error.log



ALB health checks:

\- Frontend: configured frontend health-check path.

\- Backend: HTTP /api/health on port 8000.



The backend health endpoint checks the running process; it does not

verify a successful database query. Test /api/books separately.



\## Recovery strategy



Frontend/backend:

ALBs route requests to healthy registered targets.

Restore a failed instance or launch a tested replacement and register it.

Auto Scaling and automatic EC2 replacement are not configured.



Database:

1\. Confirm replication state and replay position.

2\. Stop and disable PostgreSQL on the old primary before promotion.

3\. Promote the standby with pg\_promote.

4\. Confirm pg\_is\_in\_recovery() is false and expected data exists.

5\. Update only the database host in Secrets Manager.

6\. Restart both backend API services.

7\. Test public search and reading-list actions.

8\. Rebuild the former primary as a standby.

9\. Verify streaming replication is restored.



Never restart the old primary as an independent writable database.

For planned failover, verify the standby is caught up before promotion.



Database failover is manual and causes an interruption.

Asynchronous replication can lose recent writes during an unexpected

failure. Recovery duration was not measured during the demonstration.



\## Final verification



\- Both frontend targets healthy across two AZs.

\- Both backend targets healthy across two AZs.

\- Database standby streaming with zero bytes behind at verification.

\- Guest title and author search works.

\- Login, logout, and email verification work.

\- Saved books persist after refresh.

\- Removing a saved book works.

\- Two accounts have separate reading lists.

\- Unauthenticated reading-list requests return HTTP 401.

\- CloudWatch receives application logs.

\- SNS billing notification test email received.



\## Replacement-image limitation



The earlier Milestone 3 AMIs were created before the final reading-list

and proxy changes. They are not complete final deployment images.

Apply the final code, dependencies, certificates, service configuration,

and current secret settings before using a replacement instance.



\## Cost controls



The account remains on the AWS Free plan; resources consume available

credits. Free-plan resources should not be described as having no cost.



Controls include:

\- Billing alarm and confirmed SNS email subscription.

\- Seven-day application-log retention.

\- Small EC2 instances.

\- Review of credit usage and removal of unused resources.

\- Planned backup and cleanup after grading.



The billing alarm notifies; it does not stop resource usage.

