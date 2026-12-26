"""One file per rule. A rule's file is frozen once its exam is registered: the exam row in
reports/trials.csv carries the file's SHA-256, and the scorer refuses a file that doesn't match.
Any change is a new rule and a new trial."""
