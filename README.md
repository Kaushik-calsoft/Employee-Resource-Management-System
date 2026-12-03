## Implemented Features

### 1. Backend Development
- Developed REST APIs using **Python and FastAPI**.
- Implemented asynchronous API operations.
- Organized the application using a layered structure:
  - Routers
  - Schemas
  - Services
  - Repositories
  - Core dependencies and security

### 2. Database – Amazon DynamoDB
- Integrated Amazon DynamoDB with the FastAPI application.
- Implemented repository operations for:
  - Engineers
  - Projects
  - Allocations
  - Audit events
- Configured a DynamoDB single-table structure using partition keys (`PK`) and sort keys (`SK`).
- Created three Global Secondary Indexes:
  - GSI1
  - GSI2
  - GSI3
- Implemented DynamoDB item retrieval and CRUD operations.

### 3. Authentication – Amazon Cognito
- Integrated Amazon Cognito User Pool.
- Configured an application client for authentication.
- Implemented OAuth 2.0 Authorization Code flow with PKCE.
- Integrated Cognito authentication with Swagger UI.
- Implemented JWT access-token verification.
- Validated token signature using Cognito JWKS.
- Implemented token issuer, expiration, token-use and application-client validation.
- Retrieved authenticated user identity and group information from token claims.

### 4. Role-Based Access Control (RBAC)
Implemented role-based access for three user roles:

- **Admin:** Administrative access to application resources.
- **Project Manager:** Access to projects managed by the authenticated user and their associated allocations.
- **Engineer:** Restricted access to the engineer's own record and allocations.

Implemented authorization checks for resource ownership and role-based permissions.

### 5. Business Logic
- Implemented Engineer management operations.
- Implemented Project management operations.
- Implemented Allocation management operations.
- Added allocation validation for engineer and project existence.
- Implemented engineer active-status validation.
- Implemented project date-range validation for allocations.
- Implemented allocation percentage validation and allocation-capacity checks.
- Added audit event handling for application operations.

### 6. Error Handling
Implemented API error responses for common application scenarios:

| HTTP Status | Description |
|---|---|
| 200 | Successful request |
| 201 | Resource created |
| 204 | Resource deleted |
| 401 | Authentication required or invalid |
| 403 | Insufficient permissions |
| 404 | Resource not found |
| 409 | Duplicate resource or business-rule conflict |
| 422 | Request validation error |

### 7. API Testing
- Used FastAPI Swagger UI for API testing.
- Configured separate Cognito user sessions for Admin, Project Manager and Engineer roles.
- Verified authentication and role-based authorization.
- Tested Engineer, Project and Allocation API operations.
- Verified resource ownership restrictions and unauthorized access scenarios.