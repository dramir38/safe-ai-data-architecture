<h1 align="center"> USER GUIDE </h1>

<p align="center">
  <a href="../README.md">Overview</a> |
  <a href="SETUP_GUIDE.md">Setup Guide</a> |
  <a href="USER_GUIDE.md">User Guide</a> |
  <a href="TROUBLESHOOTING_GUIDE.md">Troubleshooting Guide</a>
</p>
Safe Production Data Access Architecture for AI Agents 

User Guide 

Prepared by: Capstone Project Team 

Audience: Standard Users, Managers, and Administrators 

 

Table of Contents 

Introduction 

User Roles and Permissions 

Accessing the Application 

3.1 Opening the Application 

3.2 First-Time Login and Forced Password Change 

3.3 Logging Out 

AI Chat Interface 

4.1 Starting a Conversation 

4.2 Submitting Database Questions 

4.3 Understanding Responses 

4.4 Query Rate Limiting 

4.5 Managing Saved Conversations 

Changing Your Password 

Session Expiration 

Manager Dashboard 

Logs Page 

User Management 

9.1 Managing User Accounts 

9.2 Account Lockout 

9.3 Administrator Password Reset 

Troubleshooting 

Security Best Practices 

Conclusion 

 

1. Introduction 

The Safe Production Data Access Architecture for AI Agents application provides users with an interface for interacting with organizational database information through an AI-powered chat system. 

Instead of requiring users to write SQL queries themselves, they can submit questions using everyday language. The AI system interprets the request and generates a candidate SQL query. Before the query can access the database, it must pass through a security proxy that validates the request against the application's security rules. 

This guide explains how to access the application, use its features, manage conversations, change passwords, and understand the security controls available to users and administrators. 

2. User Roles and Permissions 

The application uses role-based access control (RBAC). Each account is assigned a role that determines which features and administrative functions are available. 

Feature 

User 

Manager 

Administrator 

AI Chat 

Yes 

Yes 

Yes 

Conversation Management 

Yes 

Yes 

Yes 

Change Own Password 

Yes 

Yes 

Yes 

Manager Dashboard 

No 

Yes 

Yes 

Logs 

No 

No 

Yes 

User Management 

No 

No 

Yes 

2.1 Standard User 

Standard users have access to: 

AI Chat 

Saved conversation management 

Personal password changes 

2.2 Manager 

Managers have access to: 

AI Chat 

Manager Dashboard 

Saved conversation management 

Personal password changes 

2.3 Administrator 

Administrators have access to: 

AI Chat 

Manager Dashboard 

Logs 

User Management 

Saved conversation management 

Administrative account controls 

Administrators are responsible for managing user accounts, reviewing system activity, and overseeing application access. 

3. Accessing the Application 

3.1 Opening the Application 

Open the application using the web address provided by the project administrator. 

Wait for the login page to load. 

Enter your assigned username and password. 

Select Login. 

After successful authentication, the application opens the interface associated with your account role. 

 

Figure 1. Application login page. 

3.2 First-Time Login and Forced Password Change 

New users are provided with an initial temporary password when their account is created. 

For security purposes, users must change this temporary password when logging in for the first time. 

Follow these steps: 

Open the application login page. 

Enter the username and temporary password provided by the administrator. 

Select Login. 

The application prompts you to change your temporary password. 

Enter a new password. 

Confirm the new password. 

Submit the password change. 

Once the password has been successfully updated, continue into the application. 

Users should not continue using the temporary password after completing the initial login process. 

 

Figure 2. First-time password change screen. 

3.3 Logging Out 

Locate the account or logout option. 

Select Logout. 

The application ends the authenticated session and returns you to the login page. 

Logging out is recommended whenever you finish using the application, especially on shared computers. 

4. AI Chat Interface 

The AI Chat page is the primary interface for interacting with the database through natural-language questions. 

4.1 Starting a Conversation 

Log into the application. 

Open AI Chat. 

Locate the message input field. 

Enter a question about the information you want to retrieve. 

Submit the question. 

Wait for the AI system to process the request. 

Review the response displayed in the conversation. 

 

Figure 3. AI Chat interface. 

4.2 Submitting Database Questions 

Users can ask questions in everyday language instead of writing SQL statements. 

For example, the project's documented database test demonstrates the following request: 

Example question: 

"Show me the titles and rental rates of films." 

The corresponding database query uses the film table and retrieves the title and rental_rate columns. 

This example demonstrates a permitted read-only database request using documented project data. 

Users should ask questions that relate to the information available through the application's authorized database access. 

4.3 Understanding Responses 

After submitting a question, the system processes the request and returns a response. 

The system may: 

Display the requested database information. 

Provide an explanation of the results. 

Ask for clarification when a question is unclear. 

Reject a request that violates the application's security rules. 

The frontend does not directly execute SQL against the database. Database requests are processed through the backend and security proxy. 

4.4 Query Rate Limiting 

The application limits users to five AI queries per minute. 

This restriction helps prevent excessive requests and protects the backend and database from unnecessary workloads. 

How it works: 

A user submits an AI query. 

The backend checks the user's request limit. 

If the user has submitted fewer than five queries within the current one-minute window, the request can continue through normal processing. 

Once the limit has been reached, additional requests are temporarily rejected. 

The user must wait until the rate-limit window allows another request. 

Example: 

If a user submits five questions within one minute, the sixth question will be blocked until the user is permitted to submit another query. 

Users should avoid repeatedly submitting the same question when they reach the limit. 

4.5 Managing Saved Conversations 

The AI Chat interface provides conversation management so users can organize and return to previous discussions. 

Saved conversations are displayed in the sidebar. 

Opening a Previous Conversation 

Open the AI Chat page. 

Locate the conversation sidebar. 

Select the conversation you want to review. 

The application loads the saved conversation and its messages. 

Renaming a Conversation 

Locate the conversation in the sidebar. 

Select the rename option associated with that conversation. 

Enter the new conversation name. 

Save the change. 

The updated name appears in the conversation sidebar. 

Deleting a Conversation 

Locate the conversation you want to remove. 

Select the delete option. 

Confirm the deletion if prompted. 

The conversation is removed from the saved conversation list. 

Important: Only delete conversations that are no longer needed. Deleted conversations should be treated as unavailable for future access. 

 

Figure 4. Saved conversations and conversation management controls. 

5. Changing Your Password 

Users can change their passwords through the application's password change functionality. 

Changing your password regularly when necessary helps protect your account, especially if you believe your credentials may have been exposed. 

Steps to Change Your Password 

Log into the application. 

Open the account or password settings area. 

Select Change Password. 

Enter your current password. 

Enter your new password. 

Re-enter the new password to confirm it. 

Submit the password change. 

The application verifies the current password and confirms that the new password entries match. 

Once accepted, the new password replaces the previous password. 

If the current password is incorrect or the new password entries do not match, the application rejects the change and displays an error. 

<> 

Figure 5. Change password interface. 

6. Session Expiration 

For security purposes, the application uses server-managed sessions with a 30-minute expiration period. 

This means that an authenticated session expires after 30 minutes according to the application's configured session expiration policy. 

What Happens When a Session Expires? 

The user logs into the application. 

The backend creates and maintains an authenticated session. 

The session is validated when the user accesses protected application features. 

After the 30-minute expiration period, the session is no longer accepted. 

The user must log in again to continue using the application. 

Session expiration is enforced by the backend rather than relying only on the browser. 

When a user logs out, the session is also revoked so it cannot continue to authorize requests. 

Important: If the session expires while you are using the application, return to the login page and authenticate again. 

7. Manager Dashboard 

The Manager Dashboard is available to managers and administrators. 

It provides a centralized location for reviewing application activity and system performance. 

Dashboard metrics include: 

Total requests 

Approved requests 

Blocked requests 

Active users 

Recent activity 

Viewing Dashboard Information 

Log in using a manager or administrator account. 

Select Manager Dashboard from the navigation menu. 

Review the available metric sections. 

Examine recent activity for an overview of system usage. 

 

Figure 6. Manager Dashboard. 

8. Manager functions 

The Logs page is restricted to administrators. 

It provides a record of application events and administrative activity. Administrators can use this information to review system behavior and investigate unusual activity. 

8.1 Accessing Logs 

Log in using an administrator account. 

Select Logs from the navigation menu. 

Review the available log entries. 

Use the available filters to narrow the results. 

8.2 Types of Logged Events 

The application records events such as: 

User login and logout activity 

Database query requests 

AI query generation 

Security validation results 

Blocked requests 

User creation and deletion 

Role changes 

Password changes 

Administrators can use these records to review application usage, investigate issues, and monitor administrative activity. 

 

Figure 7. Administrative Logs page. 

9. User Management 

The User Management page is available only to administrators. 

It allows administrators to manage user accounts and their assigned permissions. 

9.1 Managing User Accounts 

Log in using an administrator account. 

Select User Management from the navigation menu. 

Review the available user accounts. 

Select the account that requires an administrative action. 

Use the available account management controls. 

Administrator account management includes: 

Creating user accounts 

Reviewing existing accounts 

Assigning or changing user roles 

Removing or deactivating user accounts 

Managing account access 

Administrators should assign permissions based on each user's responsibilities. 

 

Figure 8. User Management page. 

9.2 Account Lockout 

The application includes an automatic account lockout feature to help protect against repeated unsuccessful login attempts and potential brute-force attacks. 

An account is automatically locked after five consecutive failed login attempts. 

What Happens When an Account Is Locked? 

A user enters an incorrect password. 

The backend records the unsuccessful login attempt. 

The system continues tracking failed attempts. 

After five failed attempts, the account is locked. 

The account remains locked for 15 minutes. 

Once the 15-minute lockout period expires, the account automatically becomes eligible for another login attempt. 

The locked account status is maintained by the application's authentication system. 

What Should Users Do? 

If your account becomes locked: 

Stop attempting to log in. 

Wait 15 minutes for the automatic lockout period to expire. 

Return to the login page. 

Attempt to log in again using your correct credentials. 

An administrator does not have to intervene for the 15-minute lockout to expire. 

 

Figure 9. Account lockout notification. 

9.3 Administrator Password Reset and Early Account Recovery 

Although the account lockout automatically expires after 15 minutes, an administrator can help restore access sooner. 

Administrators can initiate a password reset for a user whose account has been locked or whose credentials need to be replaced. 

The recovery process is: 

Log in using an administrator account. 

Open User Management. 

Locate the affected user account. 

Initiate the administrator password reset. 

The user is required to establish a new password. 

Once the password reset and account recovery process is completed, the user can log in using the new credentials. 

This provides an additional recovery option when a user cannot wait for the automatic lockout period to expire or when the administrator believes the existing password should no longer be used. 

10. Troubleshooting 

Problem 

Possible Explanation 

Suggested Action 

Unable to log in 

Incorrect username or password 

Verify your credentials 

Account is locked 

Five unsuccessful login attempts 

Wait 15 minutes or contact an administrator for an earlier password reset 

First-time login requires a password change 

Temporary password was issued 

Complete the forced password change 

Session expired 

The 30-minute session expiration was reached 

Log in again 

Query is rejected due to rate limiting 

Five queries were submitted within one minute 

Wait until another request is permitted 

AI does not respond 

Backend or AI service may be unavailable 

Retry and report persistent problems 

Request is blocked 

Security proxy rejected the request 

Review the question and submit an authorized request 

Unable to access a page 

Account does not have the required role 

Contact an administrator 

Password change fails 

Current password is incorrect or new passwords do not match 

Check the entered passwords 

Conversation is missing 

Conversation may have been deleted or is not associated with the account 

Check the sidebar and contact an administrator if necessary 

11. Security Best Practices 

All users should follow these security recommendations: 

Keep login credentials private. 

Do not share accounts with other users. 

Change temporary passwords during the first login. 

Use strong passwords. 

Avoid repeatedly submitting incorrect passwords. 

Log out when finished using the application. 

Do not attempt to access information outside your assigned permissions. 

Avoid submitting excessive AI queries. 

Report suspicious account activity to an administrator. 

Contact an administrator if you believe your account has been compromised. 

12. Conclusion 

The Safe Production Data Access Architecture for AI Agents application provides a controlled way for users to interact with organizational database information through an AI-powered interface. 

The application combines natural-language interaction, backend processing, security validation, database access controls, and role-based permissions. 

Additional security features—including password changes, session expiration, query rate limiting, and automatic account lockout—help protect application access and maintain system reliability. 

This guide provides instructions for standard users, managers, and administrators to navigate the application and use its available features safely. 
