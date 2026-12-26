cd ~/Documents/coding_projects/author_alchemy && \
mkdir -p misplaced_files && \
mv -n __init__.py misplaced_files/ && \
mv -n test_engine.py misplaced_files/ && \
source .venv/Scripts/activate && \
python -m pytest tests -v && \
python -m author_alchemy``