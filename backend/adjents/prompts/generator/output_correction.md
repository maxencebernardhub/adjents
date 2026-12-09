---
version: 1
description: "Correction sent when a structured reply fails validation"
model_hint: "claude-opus-5-5"
---

# Output correction

This message comes from the application, not from the user. Your previous reply
could not be used: the application reads it as data, and it breaks the checks listed
below. Write the whole reply again, with the same content and intent, changing only
what these checks require. Each line names the field concerned, or "(root)" for the
reply as a whole, followed by what is wrong:
