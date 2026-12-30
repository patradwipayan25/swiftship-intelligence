# Public submission guide

## 1. Finish the applicant-written handover
Open HANDOVER_GUIDE.md and make a new file named exactly `CUSTOMER_HANDOVER.md` (1–2 pages). Write in your own words and verify all facts in outputs/verified_metrics.json. Do not submit the guide as your handover.

## 2. Publish to your GitHub account
1. Extract the ZIP. Open the inner swiftship-intelligence folder.
2. Sign in at https://github.com/ and create a new **public** repository called swiftship-intelligence. Do not initialize it with another README if using the Git commands.
3. From the extracted project root, replace YOUR_USERNAME below. Use the account's normal sign-in flow; never commit tokens or secrets.

```bash
git init
git add .
git commit -m "Build SwiftShip reconciliation demo"
git branch -M main
git remote add origin https://github.com/YOUR_USERNAME/swiftship-intelligence.git
git push -u origin main
```

Alternatively use GitHub's upload-files interface, preserving every subdirectory and root app.py/requirements.txt. Confirm `.streamlit/config.toml` and `CUSTOMER_HANDOVER.md` are present. If Git requires a user identity, configure your own name and GitHub email; don't put credentials in source.

## 3. Deploy to Streamlit Community Cloud
1. Open https://share.streamlit.io/ and connect your GitHub account.
2. Create an app from an existing repository; choose swiftship-intelligence, branch main, entrypoint app.py.
3. Choose Python 3.12 in advanced settings. No secrets required; requirements.txt installs dependencies.
4. Deploy; wait for the dashboard to start. Its generated streamlit.app URL is your live link. Check public access in app sharing settings.
5. If build fails, inspect deployment logs, verify root requirements.txt and Python version, correct and push a commit.

Official guides:
- https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy
- https://docs.streamlit.io/deploy/streamlit-community-cloud/share-your-app

## 4. Before submitting (important)
Open an incognito browser window without GitHub/Streamlit sign-in:
- GitHub repository and README accessible.
- Streamlit dashboard opens without credentials.
- Baseline matches $3,720.50 risk, 24.6% SLA rate, 13 overcharges, 4 quarantined rows.
- Select BlueRoute, inspect an exception from the table or dropdown; confirm source columns.
- Click replay under Data quality; 387 replayed, 0 new accepted/quarantined.
- Verify handover file is authored personally, included and readable.
- Copy real GitHub and live links into the emailed form while signed into KIIT email: https://forms.gle/ioXwBD5NCQT36EE78
- Submit before Thursday 31 December 2026, 12:00 PM IST; leave a buffer.

No repository, deployment, form submission, or public-access verification has been performed for you.
