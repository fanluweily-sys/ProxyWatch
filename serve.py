import os
import uvicorn

if __name__ == '__main__':
    uvicorn.run('main:app', host=os.getenv('BIND_IP','127.0.0.1'), port=8787,
                access_log=False, proxy_headers=False)
