---
name: deep-review
description: Review the material the user names from several perspectives, one frontier-tier reviewer per perspective, each a fresh process at xhigh effort. Use when the user asks for a deep review or a multi-perspective review, or names this skill.
---

# Deep review

A deep review gives each perspective a reviewer of its own: one covers what the material
states, and each further one derives a side the material leaves unstated. Every reviewer
is a frontier-tier model at xhigh effort in a fresh process. One command starts them all
and says which model family they ran on.

## Get the procedure

Run `agent-launch --review-choice TARGET --asked deep`, with the material the user named
as TARGET: `uncommitted` for the changes in the working tree, `base REF` for a branch
against the branch it started from, `commit SHA` for one commit, or `files PATH...` for
named files. Material that is none of these goes into a file first. The output ends with
the procedure for this installation: how to write the packets, and the command that runs
every reviewer.

## Run it

Follow the procedure on the material the user named. Where this session's instructions
name the path of the review-request guide, read it first and choose the perspectives and
write each reviewer's packet as it describes. The command prints how each reviewer ended
and the step that follows: take that step, and report the findings with the coverage and
uncertainty it asks for.
