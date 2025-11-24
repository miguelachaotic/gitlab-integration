from fastapi import FastAPI, Request, HTTPException, status, Depends
from dotenv import get_key
from pathlib import Path
from loguru import logger
from typing import Annotated
import subprocess
import os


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

    result = subprocess.run(
      ['git', 'pull', 'origin', 'main'],
      capture_output=True,
      text=True,
      check=False
    )

    if result.returncode != 0:
      error_message = f'Error en git pull: {result.stderr}'
      logger.error(error_message)
      raise HTTPException(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        detail=error_message
      )
    
    return {
      'output': result.stdout,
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
  
  uvicorn.run("main:app", host="0.0.0.0", port=8000, log_level="info")

