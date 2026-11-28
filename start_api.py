import os, sys
os.environ['PYTHONPATH'] = r'c:\Users\Administrator\Downloads\S1\S1;c:\Users\Administrator\Downloads\S1\S1\backend'
sys.path.insert(0, r'c:\Users\Administrator\Downloads\S1\S1')
sys.path.insert(0, r'c:\Users\Administrator\Downloads\S1\S1\backend')

# Load .env explicitly
from dotenv import load_dotenv
load_dotenv(r'c:\Users\Administrator\Downloads\S1\S1\.env')

import uvicorn
uvicorn.run('app.main:app', host='0.0.0.0', port=8000, reload=False)
