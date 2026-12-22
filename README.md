# Hostel Room Allocation System

A Streamlit application for hostel wardens to register rooms and residents, allocate beds, record check-outs and room changes, search resident allocations, and review room- and block-wise occupancy.

## Requirements

- Python 3.10 or later
- Git (for version control)

## Set up on Windows

Open this folder in VS Code, then run these commands in the integrated PowerShell terminal:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

The app creates `hostel_rooms.db` in the project folder on first launch. The database uses SQLite and contains the `rooms`, `residents`, and `allocations` tables.

## Features

- Add rooms with a block, room number, bed capacity, and room type.
- Add residents with a unique USN, name, and contact number.
- Allocate a resident to a room with a check-in date.
- Change rooms or check out a resident with an effective date.
- Search residents by USN or name and see their active room.
- Review vacant beds, room occupancy, and block-wise occupancy.
- Enforce room capacity and one active room per resident in SQLite, including when multiple requests happen close together.

## Run the tests

The database tests use temporary SQLite files and do not modify the app's database:

```powershell
python -m unittest discover -s tests -v
```

## Git and GitHub workflow

After Git is installed and configured with your GitHub identity:

```powershell
git init
git add database.py requirements.txt .gitignore
git commit -m "Create hostel allocation data layer"
git switch -c feature/occupancy-dashboard
git add app.py tests README.md
git commit -m "Add occupancy dashboard and allocation safeguards"
git remote add origin https://github.com/<your-username>/<your-repository>.git
git push -u origin feature/occupancy-dashboard
```

Replace the remote URL with the repository you create on GitHub. Include the repository URL when submitting the project.

## Screenshots and demo

Run the app, populate a few rooms and residents, then capture the app in VS Code or a browser for submission. Demonstrate adding a room and resident, allocating a bed, searching the resident, changing/checking out the room, and reviewing the occupancy tab.

## AI-assisted development

An AI coding assistant was used to translate the assessment requirements into the Streamlit interface, SQLite schema and allocation safeguards, focused database tests, and setup documentation. The generated implementation should still be reviewed and tested in the local VS Code/Python environment before submission.
