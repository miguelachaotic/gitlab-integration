from fastapi import FastAPI, Request, HTTPException, status, Depends
from dotenv import get_key
from pathlib import Path
from loguru import logger
from typing import Annotated
import subprocess
import os
import pexpect



def git_pull_with_expect():
    
    try:
        child = pexpect.spawn('git pull origin main', timeout=30)
        
        # Esperar patrones y responder
        index = child.expect(["Username for 'https://gitlab.inf.uva.es':", f"Password for 'https://{GITLAB_USERNAME}@gitlab.inf.uva.es':", pexpect.EOF])
        
        if index == 0:  # Username
            child.sendline(GITLAB_USERNAME)
            child.expect('Password:')
            child.sendline(os.getenv('GITLAB_TOKEN'))
        elif index == 1:  # Password directamente
            child.sendline(os.getenv('GITLAB_TOKEN'))
        elif index == 2:  # Confirmación
            child.sendline('yes')
            
        child.expect(pexpect.EOF)
        result = child.before.decode()
        
        return True, result
        
    except pexpect.TIMEOUT:
        logger.error("Timeout en git pull")
        return False, None
    except Exception as e:
        logger.error(f"Error: {str(e)}")
        return False, None


app = FastAPI(
  root_path='/pdsc-gitlab-integration',
  title='API Para la integración con GitLab de la asignatura Planificación y Diseño de Sistemas Computacionales'
)

API_KEY = get_key('.env', 'API_KEY', 'utf-8')
if API_KEY is None:
  raise RuntimeError('API_KEY no se encuentra en el entorno')

BUILD_PATH = get_key('.env', 'BUILD_PATH', 'utf-8') or Path(__file__).parent / 'build'
REPO_PATH = get_key('.env', 'REPO_PATH', 'utf-8') or Path('/home/usuario/pucelacar')

if REPO_PATH is None:
  raise RuntimeError('REPO_PATH no se encuentra en el entorno ni ha podido encontrar el directorio')

GITLAB_USERNAME = get_key('.env', 'GITLAB_USERNAME')
GITLAB_PASSWORD = get_key('.env', 'GITLAB_PASSWORD')

if GITLAB_USERNAME is None or GITLAB_PASSWORD is None:
  raise RuntimeError()

def decode_gitlab_header(request: Request):
  if 'X-Gitlab-Token' not in request.headers:
    logger.warning(f'Alguien ha intentado llamar sin la API_KEY: {request.client.host}')
    raise HTTPException(
      status_code=status.HTTP_401_UNAUTHORIZED,
      detail='You are not allowed to do this action'
    )
  gitlab_token_header_value = request.headers.get('X-Gitlab-Token')
  if gitlab_token_header_value != API_KEY:
    logger.warning(f'Alguien ha intentado llamar a la API con un token inválido: {request.client.host}')
    raise HTTPException(
      status_code=status.HTTP_401_UNAUTHORIZED,
      detail='You are not allowed to do this action'
    )
  return gitlab_token_header_value
  
  
GitlabHeader = Annotated[str, Depends(decode_gitlab_header)]

@app.get(
  '/build',
  status_code=status.HTTP_200_OK
)
async def build_project(_: GitlabHeader):
  try:
    
    original_cwd = os.getcwd()
    os.chdir(REPO_PATH)

    ok, result = git_pull_with_expect()

    return {
      'ok': ok,
      'output': result,
      'message': 'Git pull ejecutado correctamente'
    }
    
  except Exception as e:
    logger.error(f'Ha ocurrido un error: {str(e)}')
    raise HTTPException(
      status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
      detail=f"Ha ocurrido un error: {str(e)}"
    )
    
  finally:
    os.chdir(original_cwd)
    
    
if __name__ == "__main__":
  import uvicorn
  
  uvicorn.run("main:app", host="0.0.0.0", port=8000, log_level="info", reload=True)

