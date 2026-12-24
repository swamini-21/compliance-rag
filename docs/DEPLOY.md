# Deploying to AWS

The app runs on **Amazon ECS Express Mode**. You give it a container image and two IAM roles, and it creates the Fargate service, an HTTPS load balancer, auto scaling and logs. The Anthropic API key is kept in **AWS Secrets Manager** and passed to the container when it starts. It is never stored in the image.

```mermaid
flowchart LR
    U[Browser] -- HTTPS --> L[Application Load Balancer<br/>created by Express Mode]
    L --> T[Fargate task<br/>1 vCPU, 4 GB<br/>Streamlit :8501]
    R[(Amazon ECR<br/>compliance-rag image)] --> T
    S[(Secrets Manager<br/>ANTHROPIC_API_KEY)] --> T
    T --> A[Anthropic API]
    T --> C[CloudWatch Logs]
```

Replace `<ACCOUNT_ID>` and `<REGION>` with your own values. The commands are written for PowerShell.

## 1. Push the image to ECR

```powershell
aws ecr create-repository --repository-name compliance-rag --region <REGION>
```
```powershell
aws ecr get-login-password --region <REGION> | docker login --username AWS --password-stdin <ACCOUNT_ID>.dkr.ecr.<REGION>.amazonaws.com
```
```powershell
docker tag compliance-rag:latest <ACCOUNT_ID>.dkr.ecr.<REGION>.amazonaws.com/compliance-rag:latest
```
```powershell
docker push <ACCOUNT_ID>.dkr.ecr.<REGION>.amazonaws.com/compliance-rag:latest
```

On Windows, `docker login` can fail with "The stub received bad data", because the ECR token is too long for Windows Credential Manager. To get around it, point `DOCKER_CONFIG` at a temporary folder whose `config.json` contains `{"auths":{"<registry>":{}}}`, then log out and delete that folder after the push.

## 2. Store the API key

```powershell
aws secretsmanager create-secret --name compliance-rag/anthropic-api-key --secret-string <KEY> --region <REGION>
```

## 3. Create the roles

- **`ecsTaskExecutionRole`** (trusted by `ecs-tasks.amazonaws.com`): attach `AmazonECSTaskExecutionRolePolicy`, plus an inline policy that allows `secretsmanager:GetSecretValue` on that one secret only.
- **`ecsInfrastructureRoleForExpressServices`** (trusted by `ecs.amazonaws.com`): attach `AmazonECSInfrastructureRoleforExpressGatewayServices`.
- A new account also needs the ECS service-linked role. Create it with `aws iam create-service-linked-role --aws-service-name ecs.amazonaws.com` if it doesn't exist.

## 4. Create the service

`container.json`:
```json
{"image":"<ACCOUNT_ID>.dkr.ecr.<REGION>.amazonaws.com/compliance-rag:latest",
 "containerPort":8501,
 "secrets":[{"name":"ANTHROPIC_API_KEY","valueFrom":"<SECRET_ARN>"}]}
```

```powershell
aws ecs create-express-gateway-service --service-name compliance-rag --primary-container file://container.json --execution-role-arn arn:aws:iam::<ACCOUNT_ID>:role/ecsTaskExecutionRole --infrastructure-role-arn arn:aws:iam::<ACCOUNT_ID>:role/ecsInfrastructureRoleForExpressServices --cpu 1024 --memory 4096 --health-check-path /_stcore/health --scaling-target minTaskCount=1,maxTaskCount=1,autoScalingMetric=AVERAGE_CPU,autoScalingTargetValue=60 --region <REGION> --monitor-resources
```

- **4 GB of memory**, because the embedding model and the re-ranker are loaded in memory.
- **`/_stcore/health`** is Streamlit's built-in health page, which the load balancer checks.
- **One task (min and max 1)** keeps the cost fixed. Fargate doesn't scale to zero, so the service is billed every hour it runs.

The public URL (`https://<id>.ecs.<REGION>.on.aws`) is at `service.activeConfigurations[0].ingressPaths[0].endpoint` in the output of `aws ecs describe-express-gateway-service`.

## 5. Shut it down

Delete the Express service when you're done. That removes the load balancer and the Fargate task it created. Optionally, also delete the secret and the ECR repository.
