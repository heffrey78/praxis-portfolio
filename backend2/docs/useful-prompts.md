This isn't working. First, think for ten paragraphs about what's going on here + the best way to do this, and then implement the code. You can always add more logging if you need to. What else do you need to understand in order to identify the and fix the problem?


--------

@development.md @pipeline_params.md @prd.md @cli-flow-details.md 

Please review the  @task.md  file I would like incrementally complete this task. Don't do too much at once. Run your tests before and after you make any changes. and as a rule, you must update the task.md file when you make changes and tests pass..

I would like you to focus on the these changes first

----

Remembers, we are working in 

[absolute path]/avct/backend2

Running test with this command

 cd [absolute path]/avct/backend2 && poetry run pytest avct/tests/ -v

You must update the @task.md after each set of changes in the appropriate sections at the bottom


----


Please review the following git diff and identify if you have introduced any regressions or errors. Have you deleted any code that was previously working? Have you deviated from teh style guide in @develoment.md ? have you introduced any new inconsistencies?


----

Please review this set of recent changes. Please compare this to the guide in @development.md 

Have we introduced any regressions? Have you removed any code in error? Have we created any duplicate functionality elsewhere in the code? This is a self eval so be comprehensive. 

----

I would like you to create a code_review.md file in the backend2 docs folder 

/avct/backend2/docs

After each analysis, I would like you to add your findings related to potential regressions and concerns and what needs to be further inspected or evaluated. Be sure to identify specific files and details so we can go back and iterate on each of these findings at a later time. 