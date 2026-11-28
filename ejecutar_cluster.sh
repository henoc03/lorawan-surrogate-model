#!/usr/bin/env bash
# ──────────────────────────────────────────────────────────────────────────────────────────────────
# Flujo completo del proyecto en el clúster (Intel Xeon Gold 6338 + NVIDIA A100 80 GB).
#
#   1. Prepara el entorno (Python 3.12, requirements.txt, PyTorch con CUDA 12.8, kernel de Jupyter).
#   2. Comprueba la GPU y ajusta el paralelismo a los núcleos y la memoria asignados.
#   3. Ejecuta MachinelearningCRISP.ipynb (datos, etiquetas ITM, entrenamiento con búsqueda ampliada, evaluación,
#      despliegue) y después InvestigacionAplicado.ipynb. Cuadernos, modelos y resultados quedan en cluster/.
#   4. Registra tiempos por etapa y el uso de la GPU en logs/.
#
# Uso:
#   bash ejecutar_cluster.sh --instalar      # en el nodo de acceso (necesita internet): solo crea el entorno
#   sbatch ejecutar_cluster.sh               # trabajo completo en un nodo de cómputo
#   sbatch ejecutar_cluster.sh --rapido      # prueba rápida del flujo (LORA_RAPIDO=1, salidas en rapido/)
#   sbatch ejecutar_cluster.sh --solo crisp  # una sola etapa: crisp | investigacion
#   bash ejecutar_cluster.sh                 # también funciona sin SLURM (sesión interactiva en el nodo)
#
# Variables opcionales: LORA_PYTHON (intérprete 3.12, por defecto python3.12), LORA_VENV (entorno, por
# defecto .venv-cluster), LORA_PROCESOS (fuerza el número de procesos), LORA_REPO (raíz del repositorio).
# ──────────────────────────────────────────────────────────────────────────────────────────────────
#SBATCH --job-name=lora-ml
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=32
#SBATCH --mem=128G
#SBATCH --gres=gpu:1
#SBATCH --time=12:00:00               # la búsqueda ampliada de la fase 3 puede tomar varias horas
#SBATCH --output=lora-ml_%j.out       # no en logs/: SLURM falla si la carpeta no existe al enviar
#SBATCH --error=lora-ml_%j.out
##SBATCH --partition=gpu              # quitar un «#» y poner la partición de la A100 si el clúster lo pide
##SBATCH --account=mi_proyecto        # ídem para la cuenta de facturación

set -euo pipefail

# ── Argumentos ─────────────────────────────────────────────────────────────────────────────────────
SOLO_INSTALAR=0; RAPIDO=0; ETAPAS="crisp investigacion"
while [[ $# -gt 0 ]]; do
  case "$1" in
    --instalar) SOLO_INSTALAR=1 ;;
    --rapido)   RAPIDO=1 ;;
    --solo)     shift; ETAPAS="${1:?--solo necesita crisp o investigacion}" ;;
    -h|--help)  sed -n 2,22p "$0"; exit 0 ;;
    *) echo "Argumento desconocido: $1" >&2; exit 2 ;;
  esac
  shift
done

# ── Raíz del repositorio (sbatch ejecuta una copia del script, así que se usa SLURM_SUBMIT_DIR) ─────
REPO="${LORA_REPO:-${SLURM_SUBMIT_DIR:-$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)}}"
cd "$REPO"
[[ -d lora_sustituto && -f MachinelearningCRISP.ipynb ]] || { echo "No es la raíz del repositorio: $REPO" >&2; exit 1; }
mkdir -p logs
ID="${SLURM_JOB_ID:-local_$(date +%Y%m%d_%H%M%S)}"
log() { echo "[$(date '+%F %T')] $*"; }

# ── Módulos del clúster (ajustar a los nombres que muestre «module avail») ─────────────────────────
if command -v module >/dev/null 2>&1; then
  module load python/3.12 2>/dev/null || true
  module load cuda 2>/dev/null || true
fi

# ── Entorno de Python ──────────────────────────────────────────────────────────────────────────────
PYTHON="${LORA_PYTHON:-python3.12}"
VENV="${LORA_VENV:-$REPO/.venv-cluster}"
MARCA="$VENV/.instalado"
HUELLA="$(sha256sum requirements.txt | cut -c1-16)-torch2.11.0-cu128"

if [[ ! -f "$MARCA" || "$(cat "$MARCA")" != "$HUELLA" ]]; then
  log "Creando el entorno en $VENV"
  command -v "$PYTHON" >/dev/null || { echo "No se encontró $PYTHON; definir LORA_PYTHON o cargar el módulo" >&2; exit 1; }
  "$PYTHON" -c 'import sys; assert sys.version_info[:2] == (3, 12), sys.version' \
    || { echo "Se requiere Python 3.12 (versiones fijadas en requirements.txt)" >&2; exit 1; }
  "$PYTHON" -m venv "$VENV"
  "$VENV/bin/python" -m pip install --upgrade pip
  "$VENV/bin/python" -m pip install -r requirements.txt
  "$VENV/bin/python" -m pip install torch==2.11.0 --index-url https://download.pytorch.org/whl/cu128
  # Kernel propio dentro del entorno, para que nbconvert no use otro Python del usuario.
  "$VENV/bin/python" -m ipykernel install --sys-prefix --name lora-cluster --display-name "Python 3.12 (lora-cluster)"
  echo "$HUELLA" > "$MARCA"
fi
PY="$VENV/bin/python"
if [[ $SOLO_INSTALAR -eq 1 ]]; then log "Entorno listo en $VENV"; exit 0; fi

# ── Recursos: procesos según núcleos y memoria ─────────────────────────────────────────────────────
NUCLEOS="${SLURM_CPUS_PER_TASK:-$(nproc)}"
if [[ -n "${SLURM_MEM_PER_NODE:-}" ]]; then
  MEM_GB=$(( SLURM_MEM_PER_NODE / 1024 ))
else
  MEM_GB=$(( $(awk '/MemAvailable/ {print $2}' /proc/meminfo) / 1024 / 1024 ))
fi
# Cada proceso del simulador ocupa ~250 MB y el proceso principal hasta ~10 GB en la fase 5:
# se deja 1 GB por proceso más 16 GB de reserva.
MAX_POR_MEM=$(( MEM_GB > 24 ? MEM_GB - 16 : 8 ))
PROCESOS="${LORA_PROCESOS:-$(( NUCLEOS < MAX_POR_MEM ? NUCLEOS : MAX_POR_MEM ))}"
export LORA_PROCESOS="$PROCESOS"
export MPLBACKEND=Agg PYTHONUNBUFFERED=1
# Evita sobresuscripción: los procesos trabajadores no abren sus propios hilos de BLAS.
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
[[ $RAPIDO -eq 1 ]] && export LORA_RAPIDO=1 || unset LORA_RAPIDO
# Búsqueda de hiperparámetros ampliada (modelos.py); las salidas van a cluster/ y no tocan las entregadas.
export LORA_CLUSTER=1

log "Trabajo $ID en $(hostname)"
log "CPU: $(lscpu | awk -F: '/Model name/ {gsub(/^ +/, "", $2); print $2; exit}') | núcleos asignados: $NUCLEOS | memoria: ${MEM_GB} GB"
log "Procesos paralelos (LORA_PROCESOS): $PROCESOS | modo: $([[ $RAPIDO -eq 1 ]] && echo 'rápido (salidas en rapido/)' || echo completo)"

# ── GPU ────────────────────────────────────────────────────────────────────────────────────────────
"$PY" - <<'EOF'
import torch
assert torch.cuda.is_available(), "PyTorch no ve la GPU: revisar --gres, el módulo de CUDA o el controlador"
p = torch.cuda.get_device_properties(0)
print(f"GPU: {p.name}, {p.total_memory / 2**30:.0f} GiB, capacidad {p.major}.{p.minor} | torch {torch.__version__} (CUDA {torch.version.cuda})")
EOF
MONITOR_PID=""
if command -v nvidia-smi >/dev/null 2>&1; then
  nvidia-smi --query-gpu=timestamp,utilization.gpu,memory.used,power.draw --format=csv -l 30 \
    > "logs/gpu_${ID}.csv" 2>/dev/null &
  MONITOR_PID=$!
fi
trap '[[ -n "$MONITOR_PID" ]] && kill "$MONITOR_PID" 2>/dev/null || true' EXIT

# ── Ejecución de los cuadernos ─────────────────────────────────────────────────────────────────────
ejecutar() {
  local cuaderno="$1" t0=$SECONDS
  log "Inicio: $cuaderno"
  # Los cuadernos ejecutados van a cluster/ (o rapido/); los entregados en la raíz no se tocan.
  "$PY" -m jupyter nbconvert --to notebook --execute --output-dir "$([[ $RAPIDO -eq 1 ]] && echo rapido || echo cluster)" \
    --ExecutePreprocessor.timeout=-1 --ExecutePreprocessor.kernel_name=lora-cluster "$cuaderno"
  local s=$(( SECONDS - t0 ))
  log "Fin: $cuaderno en $(( s / 60 )) min $(( s % 60 )) s"
  echo "$ID,$cuaderno,$PROCESOS,${LORA_RAPIDO:-0},$s" >> logs/tiempos_cluster.csv
}
[[ -f logs/tiempos_cluster.csv ]] || echo "trabajo,cuaderno,procesos,rapido,segundos" > logs/tiempos_cluster.csv

T_TOTAL=$SECONDS
for etapa in $ETAPAS; do
  case "$etapa" in
    crisp)         ejecutar MachinelearningCRISP.ipynb ;;      # genera datos/procesados, modelos/ y resultados/crisp
    investigacion) ejecutar InvestigacionAplicado.ipynb ;;     # usa esos datos y modelos
    *) echo "Etapa desconocida: $etapa" >&2; exit 2 ;;
  esac
done
log "Flujo completo en $(( (SECONDS - T_TOTAL) / 60 )) min. Tiempos en logs/tiempos_cluster.csv; GPU en logs/gpu_${ID}.csv"
