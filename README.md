Hamro Chitwan News Cards
This replaces the old video workflow only if you choose to enable this workflow. It generates up to 3 square photo news cards per hourly run and posts them to the Facebook Page.
Files
main.py: RSS collection, filtering, prioritization, duplicate history and Facebook publishing.
make_image.py: 1536x1536 card design.
requirements.txt: Python dependencies.
.github/workflows/hourly-news-cards.yml: 07:00–20:00 Nepal time schedule.
GitHub setup
Put main.py and make_image.py in the repository root.
Put the workflow at .github/workflows/hourly-news-cards.yml.
Keep your logo at assets/file_00000000b28c8208bbcc5d31991825cf.png (or set LOGO_FILE).
Add repository Actions secrets FB_PAGE_ID and FB_PAGE_TOKEN.
Enable GitHub Actions and run workflow_dispatch once to test.
The card builder requires a usable news photo. If it cannot find and download one, that story is skipped. No paid API is used. GitHub Actions scheduled runs are subject to GitHub's free usage limits and schedule delays.
