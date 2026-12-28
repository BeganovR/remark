set -eu
export PYTHONDONTWRITEBYTECODE=1
python3 -m compileall -q .
for suite in profile vocabulary format guard download; do
    python3 -m unittest discover -s tests -p "test_${suite}.py"
done
