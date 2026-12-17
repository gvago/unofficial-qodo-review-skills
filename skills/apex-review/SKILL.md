---
name: apex-review
description: "Use when a PR diff adds or modifies Salesforce Apex classes, triggers, trigger handlers, SOQL/SOSL queries, DML, callouts, async jobs or Apex tests (.cls, .trigger). Answers: will this change hit a governor limit on a 200-record batch, bypass record or field access, or break when deployed to another org? Flags SOQL, DML, callouts or async enqueues executed once per record inside a loop (including through helper methods the loop calls in unchanged classes), classes doing data access without a sharing declaration, queries or DML that skip the access mode the repo's other classes use, hardcoded record IDs, single-record trigger assumptions, logic in trigger bodies, and unsafe callouts. Skip for metadata-only, LWC/Aura-only, static-resource and formatting-only diffs."
license: Apache-2.0
metadata:
  author: PR Agent Pro Team
  adapted_by: restructured for steering by gvago
  source: PMD Apex ruleset (https://github.com/pmd/pmd, BSD-2-Clause) + Salesforce Apex governor-limit docs
  variant: review
  version: 2.0.1
---

# Apex review

A review lens for one question about changed Apex: **will this change hit a
governor limit on a 200-record batch, bypass record or field access, or break
when deployed to another org?** It supplies review criteria; it does not
deploy, run tests or run PMD.

Apex code that looks correct (a query inside a loop, a literal record type ID)
passes single-record unit tests and fails in production on bulk loads or in a
different org. Report these findings even when the code works for one record.

## How to apply

1. Run every check below (APX1–APX15) against the changed code. Quote the
   check's **Check** line as the guidance behind each finding and give its ID.
2. Read beyond the hunk. A trigger fires once per batch of up to 200 records,
   so the per-record cost is whatever runs inside loops over those records.
   For each changed loop over records, open every method it calls, including
   methods in unchanged classes (selectors, services, utilities), and see what
   they do per call.
3. Report only on changed lines. When the evidence lives in an unchanged class
   (a selector that queries per call, the repo's access-mode convention, an
   existing trigger on the same object), anchor the finding on the changed
   line that depends on it and cite the unchanged class and line.
4. You cannot deploy, run tests or query an org. Do not ask for it and do not
   make a finding depend on it.

## Checks

### Governor limits

### APX1. Limit-consuming operation per loop iteration
- **Check:** Code must not execute SOQL, SOSL, DML, `Database.*` calls, callouts, `System.enqueueJob`, `@future` calls, `Messaging.sendEmail` or `Approval.process` once per record, that is, inside a loop over records (including `Trigger.new`) or in a method that such a loop calls.
- **How to find:** For each changed `for`/`while`/`do` loop over records or IDs, list every statement and method call in the loop body. Open each called method (also in unchanged classes, and their callees) and look for `[SELECT`, `Database.query`, `insert`/`update`/`upsert`/`delete`/`undelete`, `Database.insert/update/...`, `Http.send`, `System.enqueueJob`. Any hit is a finding; name the helper class and line. A handler or service that runs once per trigger invocation and makes one bulk call for all records is not a finding.
- **Consequence:** `System.LimitException` once a batch exceeds 100 queries, 150 DML statements, 100 callouts or 50 enqueued jobs; the whole transaction rolls back → action required.
- **Fix:** collect IDs before the loop, query once with `WHERE Id IN :ids` into a `Map`, look up inside the loop; add changed records to a list and run one DML after the loop. If a helper only offers a single-record method, add or use its bulk variant.

### APX2. Expensive describe per iteration
- **Check:** `Schema.getGlobalDescribe()`, `getDescribe()` and record-type lookups must not run once per loop iteration.
- **How to find:** Look for these calls inside changed loops and in methods those loops call.
- **Consequence:** CPU-time limit on bulk loads → recommended.
- **Fix:** compute once before the loop and reuse.

### APX3. Unbounded query
- **Check:** A query on a large or growing object must have a selective `WHERE` or a `LIMIT`.
- **How to find:** Grep changed SOQL for `FROM` with no `WHERE` and no `LIMIT`; ignore small configuration objects and custom metadata.
- **Consequence:** 50,000-row limit or heap limit as data grows → recommended.
- **Fix:** filter by the IDs or criteria actually needed.

### Access and security

### APX4. Data access in a class with no sharing declaration
- **Check:** A class that runs SOQL, SOSL or DML must declare `with sharing`, `inherited sharing`, or `without sharing` with the reason visible.
- **How to find:** For each new or changed class, read its declaration line. If it has no sharing keyword and the class (or a method the diff adds to it) queries or writes data, it is a finding. Inner classes inherit from the outer class only when declared `inherited sharing`.
- **Consequence:** the class runs in system context when called from an entry point that does not set sharing, exposing records the user cannot see → action required.
- **Fix:** add `with sharing` (or `inherited sharing` for utilities called from several contexts).

### APX5. Query or DML that skips the repo's access mode
- **Check:** New queries and DML must enforce object and field access the same way the repository's existing classes do (`WITH USER_MODE`, `WITH SECURITY_ENFORCED`, `AccessLevel.USER_MODE`, `Security.stripInaccessible`, or explicit `isAccessible()`/`isUpdateable()` checks).
- **How to find:** Open two or three existing selectors or services in the repo and note the access mode they use. For each changed query and DML statement, check it uses the same mechanism. If the repo has no convention, flag only user-facing entry points (`@AuraEnabled`, `@RestResource`, `@InvocableMethod`, Visualforce controllers).
- **Consequence:** users read or modify fields their profile hides → action required on user-facing entry points, recommended elsewhere.
- **Fix:** add the same access-mode clause the repo uses.

### APX6. Dynamic SOQL built from input
- **Check:** `Database.query` and `Database.countQuery` strings must not concatenate variables that come from parameters, records or request input; use bind variables or `Database.queryWithBinds`.
- **How to find:** Grep changed lines for `Database.query(` and string `+` near `WHERE`, `LIKE`, `ORDER BY`. Trace concatenated variables back to their source.
- **Consequence:** SOQL injection exposes or alters other records → action required.
- **Fix:** `:bindVar`, `Database.queryWithBinds`, or an allow-list for field names; `String.escapeSingleQuotes` only for values that cannot be bound.

### APX7. Unsafe callout or output
- **Check:** Callouts must use Named Credentials over `https`, crypto keys and IVs must not be literals, and values from URL parameters or records must not reach output or redirects unescaped.
- **How to find:** Grep for `setEndpoint(` with a literal URL or `http://`, credentials or tokens in headers, `ApexPages.currentPage().getParameters()`, `new PageReference(` with input, `addError(..., false)`, and `Crypto.` calls with `Blob.valueOf('...')` keys or IVs.
- **Consequence:** leaked credentials, cleartext traffic, XSS or open redirect → action required.
- **Fix:** `callout:Named_Credential/...`; `Crypto.generateAesKey` / managed IVs; escape or validate the value; leave `addError` escaping on.

### Org portability and triggers

### APX8. Hardcoded record ID
- **Check:** Apex must not contain literal Salesforce IDs (record types, profiles, users, queues, groups, records).
- **How to find:** Grep changed lines for 15- or 18-character string literals matching `'[a-zA-Z0-9]{15}([a-zA-Z0-9]{3})?'` that start with a known key prefix (`001`, `003`, `005`, `006`, `00G`, `00e`, `012`, `00D`, `a0`...). Also check comparisons like `RecordTypeId == '...'`.
- **Consequence:** IDs differ between sandboxes, scratch orgs and production; the code silently stops matching after deployment → action required.
- **Fix:** `Schema.SObjectType.X.getRecordTypeInfosByDeveloperName().get('Name').getRecordTypeId()`, a query by DeveloperName, or Custom Metadata.

### APX9. Single-record trigger assumption
- **Check:** Trigger code must process every record in `Trigger.new`/`Trigger.old`, not only index 0, and must look up old values through `Trigger.oldMap`.
- **How to find:** Grep changed trigger and handler code for `Trigger.new[0]`, `Trigger.old[0]`, `.get(0)` on trigger lists, and `Trigger.new.size() == 1` guards that skip bulk.
- **Consequence:** bulk inserts and data loads process only the first record → action required.
- **Fix:** iterate the list; key old values by ID from `Trigger.oldMap`.

### APX10. Logic in the trigger body or a second trigger on the object
- **Check:** Trigger files must delegate to a handler class, and an object must not get a second trigger.
- **How to find:** Read changed `.trigger` files for anything beyond a handler call. Search the repo's `triggers/` folder for other triggers on the same object.
- **Consequence:** execution order between triggers is undefined; logic cannot be reused or bulk-tested → recommended.
- **Fix:** move the logic into the object's existing handler.

### APX11. DML in a constructor or initializer
- **Check:** Constructors, static initializers and Visualforce getters must not run DML.
- **How to find:** Read changed constructors and `get` methods of controllers.
- **Consequence:** loading a page changes data (CSRF) → recommended.
- **Fix:** move the DML into an explicit action method.

### Async, errors, surface

### APX12. Async job without failure handling
- **Check:** A new Queueable must attach a `Finalizer` or otherwise record failures, and new async work should use Queueable rather than `@future`.
- **How to find:** For each new `implements Queueable`, look for `System.attachFinalizer`. Flag new `@future` methods as informational.
- **Consequence:** failed jobs disappear without a trace → recommended.
- **Fix:** attach a Finalizer that logs or retries.

### APX13. Swallowed exception or new `global` surface
- **Check:** `catch` blocks must not be empty or log-and-continue on DML failures that leave data half-written, and new `global` classes or methods must not be added outside a managed package.
- **How to find:** Read changed `catch` blocks and new declarations using `global`.
- **Consequence:** silent partial updates; `global` signatures can never be changed or removed → recommended.
- **Fix:** rethrow, `addError`, or use `Database.*(records, false)` and handle each result; use `public`.

### APX14. Tests that cannot fail or depend on org data
- **Check:** New test classes must not use `seeAllData=true`, new test methods must assert outcomes, and tests must use `@isTest` instead of `testMethod`.
- **How to find:** Read changed test classes.
- **Consequence:** tests pass without checking behaviour, or fail in orgs without the expected data → recommended.
- **Fix:** create test data in `@testSetup`; add `Assert.areEqual` on the outcome.

### APX15. Types that misbehave as map keys or shadow system types
- **Check:** A `Map` or `Set` must not be keyed by an interface type whose implementations rely on an abstract class's `equals`/`hashCode`, and a new class, interface or enum must not reuse the name of a `System` or `Schema` type.
- **How to find:** For each new `Map<`/`Set<` declaration, check whether the key type is an interface; for each new type declaration, compare its name with built-in types (`Account`, `Database`, `Test`, `Schema`, `Type`, `Limits`, `String`...).
- **Consequence:** lookups miss existing keys; references silently resolve to the wrong type → recommended.
- **Fix:** key by a concrete class or a stable field; rename the type.

## What NOT to flag

- A query or DML that runs once before or after the loop, with lookups through a `Map` inside it (already bulkified).
- A helper method called in a loop that only reads from a cache or a `Map` filled earlier.
- DML inside a loop over a fixed, small number of items that is not record-driven (for example, two setup records in a test).
- Classes with no SOQL, SOSL or DML (APX4 does not apply); trigger files themselves (they always run in system context).
- Access-mode differences when the repo has no convention and the code is not a user-facing entry point.
- Literal IDs in test classes created by the test itself, or 15/18-character strings that are not IDs.
- `without sharing` with a visible reason (for example, a system-integration user job).
- Generic logic errors, null checks and naming with no check here; the general reviewer covers them.
- Anything that needs a deployment, a test run or org data to confirm.

## Source and attribution

Checks are derived from the **PMD Apex ruleset**
(https://github.com/pmd/pmd, BSD-2-Clause), mainly `OperationWithLimitsInLoop`,
`OperationWithHighCostInLoop`, `AvoidNonRestrictiveQueries`,
`ApexSharingViolations`, `ApexCRUDViolation`, `ApexSOQLInjection`,
`ApexSuggestUsingNamedCred`, `ApexInsecureEndpoint`, `ApexOpenRedirect`,
`ApexXSSFromURLParam`, `ApexXSSFromEscapeFalse`, `AvoidHardcodingId`,
`AvoidDirectAccessTriggerMap`, `AvoidLogicInTrigger`, `ApexCSRF`,
`QueueableWithoutFinalizer`, `AvoidFutureAnnotation`, `EmptyCatchBlock`,
`AvoidInterfaceAsMapKey`, `TypeShadowsBuiltInNamespace`,
`AvoidGlobalModifier`, `ApexUnitTestShouldNotUseSeeAllDataTrue`,
`ApexUnitTestClassShouldHaveAsserts`, and from Salesforce's published Apex
governor-limit guidance. This skill is original prose for PR review, licensed
Apache-2.0; it copies no PMD source text.

For *writing* Salesforce code, see Salesforce's official skills at
https://github.com/forcedotcom/sf-skills.
