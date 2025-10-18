# Docker (prévia)
> A imagem inclui Tesseract e utilitários PDF. Nesta etapa usamos apenas para validar build.

## Build e run
```bash
docker build -t nfe_robot:dev -f docker/Dockerfile .
docker run --rm -it --env-file .env nfe_robot:dev
```
