## Plan
- PlanTrackingPost and `basstler plan-tracking-issue open`, which records tracking_issue
- plan-create step 9 runs it after the first save
- Open the recurring-concerns tracking issue with it

## Done
- e6529a3f: post class, command, ManifestText.with_top_level_field, plan-create steps 5 and 9
- 260d35ff: code-review fixes (reruns reuse the open plan-tracking issue, plan page checked first)
- recurring-concerns tracking issue #385 opened by the command and recorded (notes 68cb5d74)

## Next
- Wait for CI on 260d35ff and for the user's review of draft #384
- Open questions for the user: title prefix as a StrEnum member? missing `following` key error
