## Run it on a schedule (Windows Task Scheduler)

1. Save this as `run_daily.bat` in the project folder. Make the `logs` folder
   first. Change the path to your own.

       @echo off
       cd /d "C:\Users\YourName\builder-backward-prj"
       ".venv\Scripts\python.exe" run.py >> logs\run.log 2>&1

2. Open **Task Scheduler**. Click **Create Task**.
3. **General**: name it `Builder Backward`. Choose **Run whether user is logged
   on or not**.
4. **Triggers**: **New**, **Daily**, pick a time, **OK**.
5. **Actions**: **New**, **Start a program**. Program:
   `C:\Users\YourName\builder-backward-prj\run_daily.bat`. Start in:
   `C:\Users\YourName\builder-backward-prj`.
6. Click **OK**. Enter your Windows password when Windows asks.
7. Right-click the task, **Run**. Then open `logs\run.log`.
