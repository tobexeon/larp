@echo off
rem x86-64-v3 (AVX2/BMI2) for the whole layer: vector hashing, memcpy and byte
rem loops. Set here rather than in `.cargo/config` so that a plain `cargo test`
rem keeps a baseline target and only the build this file makes is sped up.
set RUSTFLAGS=-C target-cpu=x86-64-v3
call "C:\Program Files (x86)\Microsoft Visual Studio\18\BuildTools\VC\Auxiliary\Build\vcvars64.bat" >nul
cd /d "%~dp0"
cargo build --release -p larp
echo EXITCODE=%ERRORLEVEL%
