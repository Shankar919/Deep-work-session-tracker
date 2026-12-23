@echo off
echo Setting up backend...
python -m venv env
call env\Scripts\activate.bat
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m alembic upgrade head

echo Setting up frontend...
cd frontend
npm.cmd install
cd ..

echo Setup complete.
