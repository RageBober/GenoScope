@echo off
wsl -d Ubuntu -- bash -c "source ~/miniforge3/bin/activate && bcftools %*"
