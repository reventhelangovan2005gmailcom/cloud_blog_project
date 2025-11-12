    # Cloud-based Blogging Platform (Flask)


    ## What this project contains


    - A simple Flask-based blog where users can create posts with optional image uploads.
    - Images are uploaded to **AWS S3** when environment variables for S3 are provided; otherwise images are stored locally in `uploads/`.
    - SQLite database by default (`blog.db`).


    ## Run locally (A to Z)


    1. Install Python 3.11+ and VS Code. Create a virtual environment in the project directory:

```
python -m venv venv
source venv/bin/activate   # (mac/linux)  or venv\Scripts\activate (Windows)
```

2. Install dependencies:

```
pip install -r requirements.txt
```

3. (Optional) Create a `.env` file to store secrets. Example `.env` (DO NOT commit this):

```
SECRET_KEY=replace-with-a-secret
S3_BUCKET=your-s3-bucket-name
S3_REGION=us-east-1
AWS_ACCESS_KEY_ID=YOURKEY
AWS_SECRET_ACCESS_KEY=YOURSECRET
```

If you do not set `S3_BUCKET`, the app will save uploads locally in `uploads/`.

4. Start the app:

```
python main.py
```

Open http://127.0.0.1:5000 in your browser.


## Deploy on Render (Quick steps)

1. Create a GitHub repo and push this project.
2. Sign up / log in to Render.
3. On Render dashboard > New > Web Service. Connect your GitHub repo and pick the repo.
4. Set Build Command: `pip install -r requirements.txt`
   Set Start Command: `gunicorn main:app`
5. Add environment variables on Render (S3 keys, SECRET_KEY). If you want to use Render's managed Postgres, set `DATABASE_URL` accordingly.
6. Deploy and open the app URL. See Render docs: https://render.com/docs/deploy-flask


## Notes on S3

- Create an S3 bucket and an IAM user with programmatic access and attach a policy that allows `s3:PutObject` and `s3:GetBucketLocation` and `s3:ListBucket` for that bucket.
- Keep your `AWS_ACCESS_KEY_ID` and `AWS_SECRET_ACCESS_KEY` secret. On Render add them as environment variables.


## Files included

- main.py: Flask app
- requirements.txt
- templates/: HTML templates
- static/: CSS
- README.md


Happy building!
