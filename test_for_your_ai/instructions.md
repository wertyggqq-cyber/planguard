# PlanGuard test walkthrough

This demo shows how PlanGuard compares changed files with tasks in a plain-text project plan.

## Preparation

Run the commands from the root of the PlanGuard repository. The demo plan is located at `test_for_your_ai/PLAN.txt`.

Create two files inside the `test_for_your_ai` directory.

### File 1: index.html

```html
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Demo site</title>
    <link rel="stylesheet" href="style.css">
</head>
<body>
    <h1>Hello, world!</h1>
    <p>This is a demo page for PlanGuard.</p>
</body>
</html>
```

### File 2: style.css

```css
body {
    font-family: Arial, sans-serif;
    margin: 0;
    padding: 20px;
    background-color: #f0f0f0;
}

h1 {
    color: #333;
    text-align: center;
}

p {
    color: #666;
    text-align: center;
}
```

## Step 1: Check the files listed in the plan

```bash
python -m planguard check --plan test_for_your_ai/PLAN.txt --files "test_for_your_ai/index.html,test_for_your_ai/style.css"
```

**Expected result:** both files are associated with the demo task, so no warnings are reported.

## Step 2: Add a file that is not listed in the plan

Create `test_for_your_ai/database.py`:

```python
def connect_to_database():
    print("Connecting to the database...")
    return True
```

Run the check again:

```bash
python -m planguard check --plan test_for_your_ai/PLAN.txt --files "test_for_your_ai/index.html,test_for_your_ai/style.css,test_for_your_ai/database.py"
```

**Expected result:** PlanGuard warns that `test_for_your_ai/database.py` is not associated with any task in the plan.

Add `--strict` to turn warnings into a non-zero exit code, which is useful in CI.

## What this demo demonstrates

- Files associated with a task pass the plan check.
- Files that are not listed in the plan produce a warning.
- The `--strict` option lets an automated check fail when warnings are present.
