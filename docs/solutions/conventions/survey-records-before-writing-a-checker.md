---
title: Survey real records before writing a checker on a trust boundary
date: 2026-12-15
module: dv manager-mode
problem_type: convention
tags: [verification, pagination, briefs]
---

# Survey real records before writing a checker on a trust boundary

Before writing a checker that decides whether an action is authorized, inspect
real records across pages. Record which items and pages you checked, the field
names and variants you saw, and how you recognized the last page. Mark gaps in
the brief. Test each observed shape and verify that an incomplete read cannot
grant permission.

On Skills PR 156, the first page of one Orca item missed what a survey of 152
items revealed. Events used `kind`, pages held 50 events and answers took three
forms. Treat those as observations from that sample, not a permanent schema.
