<h1 align="center"> USER GUIDE </h1>

<p align="center">
  <a href="../README.md">Overview</a> |
  <a href="SETUP_GUIDE.md">Setup Guide</a> |
  <a href="USER_GUIDE.md">User Guide</a> |
  <a href="TROUBLESHOOTING_GUIDE.md">Troubleshooting Guide</a>
</p>

# Safe Production Data Access Architecture for AI Agents

## User Guide

**Prepared by:** Capstone Project Team

**Audience:** Standard Users, Managers, and Administrators

---

## Table of Contents

1. [Introduction](#1-introduction)
2. [User Roles and Permissions](#2-user-roles-and-permissions)
3. [Accessing the Application](#3-accessing-the-application)
4. [AI Chat Interface](#4-ai-chat-interface)
5. [Changing Your Password](#5-changing-your-password)
6. [Session Expiration](#6-session-expiration)
7. [Manager Dashboard](#7-manager-dashboard)
8. [Logs Page](#8-logs-page)
9. [User Management](#9-user-management)
10. [Troubleshooting](#10-troubleshooting)
11. [Security Best Practices](#11-security-best-practices)
12. [Conclusion](#12-conclusion)

---

## 1. Introduction

The Safe Production Data Access Architecture for AI Agents application provides users with an interface for interacting with organizational database information through an AI-powered chat system.

Instead of requiring users to write SQL queries themselves, they can submit questions using everyday language. The AI system interprets the request and generates a candidate SQL query. Before the query can access the database, it must pass through a security proxy that validates the request against the application's security rules.

This guide explains how to access the application, use its features, manage conversations, change passwords, and understand the security controls available to users and administrators.

## 2. User Roles and Permissions

The application uses Role-Based Access Control (RBAC). Each account is assigned a role that determines which features and administrative functions are available.

### Permissions Matrix

| Feature | Standard User | Manager | Administrator |
|---|:---:|:---:|:---:|
| AI Chat | Yes | Yes | Yes |
| Conversation Management | Yes | Yes | Yes |
| Change Own Password | Yes | Yes | Yes |
| Manager Dashboard | No | Yes | Yes |
| Logs | No | No | Yes |
| User Management | No | No | Yes |

### 2.1 Standard User

Standard users have access to:

- AI Chat
- Saved conversation management
- Personal password changes

### 2.2 Manager

Managers have access to:

- AI Chat
- Manager Dashboard
- Saved conversation management
- Personal password changes

### 2.3 Administrator

Administrators have access to:

- AI Chat
- Manager Dashboard
- Logs
- User Management
- Saved conversation management
- Administrative account controls

Administrators are responsible for managing user accounts, reviewing system activity, and overseeing application access.

## 3. Accessing the Application

### 3.1 Opening the Application

1. Open the application using the web address provided by the project administrator.
2. Wait for the login page to load.
3. Enter your assigned username and password.
4. Select **Login**.
5. After successful authentication, the application opens the interface associated with your account role.

### 3.2 First-Time Login and Forced Password Change

New users are provided with an initial temporary password when their account is created.

For security purposes, users must change this temporary password when logging in for the first time.

Follow these steps:

1. Open the application login page.
2. Enter the username and temporary password provided by the administrator.
3. Select **Login**.
4. The application prompts you to change your temporary password.
5. Enter a new password.
6. Confirm the new password.
7. Submit the password change.
8. Once the password has been successfully updated, continue into the application.

Users should not continue using the temporary password after completing the initial login process.

### 3.3 Logging Out

1. Locate the account or logout option.
2. Select **Logout**.
3. The application ends the authenticated session and returns you to the login page.

Logging out is recommended whenever you finish using the application, especially on shared computers.

## 4. AI Chat Interface

The AI Chat page is the primary interface for interacting with the database through natural-language questions.

### 4.1 Starting a Conversation

1. Log into the application.
2. Open **AI Chat**.
3. Locate the message input field.
4. Enter a question about the information you want to retrieve.
5. Submit the question.
6. Wait for the AI system to process the request.
7. Review the response displayed in the conversation.

### 4.2 Submitting Database Questions

Users can ask questions in everyday language instead of writing SQL statements.

**Example question:**

> Show me the titles and rental rates of films.

The corresponding database query uses the `film` table and retrieves the `title` and `rental_rate` columns.

This example demonstrates a permitted read-only database request using documented project data.

Users should ask questions that relate to the information available through the application's authorized database access.

### 4.3 Understanding Responses

After submitting a question, the system processes the request and returns a response.

The system may:

- Display the requested database information.
- Provide an explanation of the results.
- Ask for clarification when a question is unclear.
- Reject a request that violates the application's security rules.

The frontend does not directly execute SQL against the database. Database requests are processed through the backend and security proxy.

### 4.4 Query Rate Limiting

The application limits users to **five AI queries per minute**.

This restriction helps prevent excessive requests and protects the backend and database from unnecessary workloads.

**How it works:**

1. A user submits an AI query.
2. The backend checks the user's request limit.
3. If the user has submitted fewer than five queries within the current one-minute window, the request can continue through normal processing.
4. Once the limit has been reached, additional requests are temporarily rejected.
5. The user must wait until the rate-limit window allows another request.

**Example:**

If a user submits five questions within one minute, the sixth question will be blocked until the user is permitted to submit another query.

Users should avoid repeatedly submitting the same question when they reach the limit.

### 4.5 Managing Saved Conversations

The AI Chat interface provides conversation management so users can organize and return to previous discussions.

Saved conversations are displayed in the sidebar.

#### Opening
