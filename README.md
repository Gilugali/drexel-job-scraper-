# Drexel Jobs Bot

This app finds jobs for Drexel students and shows them on one website that runs on your computer.

It looks for on-campus jobs and software jobs. It can also email you and apply to some jobs for you.

## Before you start

You need:

- A Linux or Mac computer
- Python 3
- A Drexel account

## Start the app for the first time

Open a terminal and go to the project folder. Then run these 3 commands, one at a time:

```bash
./setup.sh
source .venv/bin/activate
uvicorn api:app --reload --port 8010
```

Keep the terminal open. Now open this link in your browser:

**http://localhost:8010**

You should see the dashboard.

## Start the app next time

You only need to run `./setup.sh` once. After that, go to the project folder and run:

```bash
source .venv/bin/activate
uvicorn api:app --reload --port 8010
```

Then open **http://localhost:8010**.

## Stop the app

Go to the terminal and press `Ctrl + C`.

## Add your settings

1. Open the app and click **Settings**.
2. Add your Drexel login and email details.
3. Save your settings.
4. Find **DrexelOne Browser Session** and start it. A browser window will open.
5. Log in to DrexelOne and finish Duo. Then click **Done** in the app.

If you use Gmail for emails, use a Gmail App Password. Do not use your normal password.

Your settings stay in a file called `.env`. This file has your passwords, so never share it or upload it.

## Be careful with "Scan for Jobs"

The **Scan for Jobs** button does real things:

- It searches job websites.
- It can send you an email.
- It can apply to Handshake jobs with your real account and resume.

Only click it when you are ready for this. You can look at the dashboard and jobs safely without clicking it.

## If something goes wrong

**The page is white or blank**

Stop the app, start it again, then refresh the page.

**"Address already in use"**

Another app is using that port. Change `8010` to `8011` in the command, then open http://localhost:8011.

**"No module named fastapi"**

The Python setup is old or broken. Delete it and set it up again:

```bash
rm -rf .venv
./setup.sh
```

**"uvicorn: command not found"**

Run `source .venv/bin/activate`, then try again.
