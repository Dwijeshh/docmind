# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

The owner demonstrates DocMind as a portfolio project. Local admin and viewer accounts exercise different document permissions with fictional data.

## Product Purpose

People upload a collection of documents and ask specific or broad questions. An answer must point to accessible source passages, preserve dates and locators, and say when supporting evidence is missing.

## Operating Context

The local stack runs through Docker Compose. Admins upload synthetic PDF, DOCX, or TXT files and manage accounts and document roles. Signed-in viewers ask questions and read only granted documents.

## Capabilities and Constraints

M1 ingestion and M2 retrieval are implemented. M3 adds local username/password accounts, admin-only uploads, role-based document access, and a chat workspace with document and source panels. Ollama is the default local provider. Real documents, paid APIs, and cloud resources are outside the local demo scope.

## Evidence on Hand

The repository includes small fictional leave-policy documents and tests. Evaluation results remain TBD until M4.

## Product Principles

- Show the passage behind every cited answer.
- Keep permissions in the database query that selects evidence.
- Make missing evidence and incomplete indexing visible.
- Use fictional data for demos and tests.
