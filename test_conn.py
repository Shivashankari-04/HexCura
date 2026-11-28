"""Try many password variants for Supabase."""
import sys, urllib.parse
sys.path.insert(0, 'c:\\Users\\Administrator\\Downloads\\S1\\S1\\backend')
from sqlalchemy import create_engine, text

HOST = "aws-1-ap-southeast-2.pooler.supabase.com"
USER = "postgres.sxhqlttomwndznkemmra"
DB   = "postgres"

# Try without square brackets too
passwords = [
    'Sanjana@123',
    'Sanjana@12345',
    '[Sanjana@123]',
    '[Sanjana@12345]',
    'sanjana@123',
    'Sanjana123',
    'Sanjana@1234',
]

for pwd in passwords:
    encoded = urllib.parse.quote(pwd, safe='')
    url = f"postgresql+psycopg2://{USER}:{encoded}@{HOST}:5432/{DB}"
    print(f"Testing password '{pwd}': ...", end='', flush=True)
    try:
        e = create_engine(url, connect_args={'sslmode': 'require'}, pool_pre_ping=True)
        with e.connect() as c:
            v = c.execute(text('SELECT version()')).scalar()
            print(f" ✅ SUCCESS!")
            print(f"   Version: {str(v)[:60]}")
            print(f"\n✅ WORKING PASSWORD: {pwd}")
            print(f"✅ WORKING URL (raw): postgresql://{USER}:{pwd}@{HOST}:5432/{DB}")
            sys.exit(0)
    except Exception as ex:
        msg = str(ex)
        if 'password authentication failed' in msg:
            print(f" ❌ Wrong password")
        elif 'ENOTFOUND' in msg:
            print(f" ❌ Project paused/not found")
        else:
            print(f" ❌ Other error: {msg[:60]}")

print("\n⚠️  None of the passwords worked.")
print("Please go to Supabase Dashboard → Settings → Database → Reset Database Password")
print("Then share the new password with me.")
