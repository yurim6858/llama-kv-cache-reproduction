# llama.cpp CPU KV 캐시 요구 페이징 재현 실험

최대 컨텍스트를 크게 잡아도 대화가 짧으면 RAM을 덜 쓸 수 있을까? 팀의 실험용 패치를 적용한 Linux 환경에서 같은 실행 파일의 환경변수만 바꿔 비교했다. 이 폴더는 팀의 구현을 검증하기 위한 별도 실험 기록이다.

**전체 순회 완료 · 2026-12-14 19:50:36–21:11:31 KST**  
[원 보고서와 항목별 비교](COMPARISON.md) · [반복별 측정값](results/measurements.csv) · [조건별 중앙값](results/medians.csv) · [한도 실험 실패 내역](results/review.csv)

## 주요 발견

![최대 컨텍스트 크기에 따른 초기 KV 메모리 비교](docs/figures/context.png)

**왜 팀의 실험은 약 14,500토큰에서 멈추고 재현 실험은 성공했을까?** 두 환경이 모두 처리한 세 입력에서 재현 환경의 최대 RssAnon은 평균 204.7MiB 낮았다. 입력 길이에 따른 증가량은 양쪽 모두 토큰당 약 32.8KiB였다. 빌드 설정만으로 차이의 원인을 확정할 수는 없다.

[205MiB 차이 분석과 추가 검증 계획](docs/memory-analysis.md)

![입력 길이별 두 환경의 RssAnon과 메모리 부족 발생 지점](docs/figures/s1.png)

### 핵심 결과

**짧은 대화 및 유휴 서버에서 RAM 절약 효과를 재확인했다.** 실제 처리 가능한 최대 입력 길이는 이번 실험만으로 확정할 수 없다.

| 지표 | 팀 보고서 | 이번 재현 |
|---|---:|---:|
| 32K 설정, KV 초기 점유 추정치 (기존 → 개선) | 1,006 → 6.7MiB | 1,021.4 → 5.6MiB |
| 4,096토큰 생성, FA 켜짐, 개선 방식 최대 KV 추정치 | 134.9MiB | 133.8MiB |
| RAM 1,538MiB에서 기존 방식 3회 성공 최대 설정 | 15,360 | 22,528 |
| 같은 한도에서 개선 방식 시작 성공 | 131,072까지 | 131,072까지 |
| 개선 방식 약 14,500토큰 입력 | OOM | 성공, 최대 RssAnon 1,374.4MiB |
| 생성 결과 일치 / 두 방식의 PPL | 6/6 · 14.8702 | 6/6 · 14.8893 |
| 8슬롯 대기 RssAnon (기존 → 개선) | 2,894 → 848MiB | 2,118.6 → 98.9MiB |

**실행 기록**　상태가 있는 251건 중 OK 234건, OOM 12건, FAILED 5건이다. 출력 비교 6건도 OK에 포함된다. 별도 단계·입력·한도·벤치마크 세부값 43행을 더해 전체 CSV는 294행이다.

- 04에서 기존 방식의 OOM 12건과 131,072 설정에서 4GiB 버퍼 할당 실패 3건이 발생했다. S2에서 기존 방식의 16·32슬롯은 각각 4·8GiB 할당에 실패했다. 개선 방식은 두 슬롯 조건에서 요청을 모두 처리했다.
- 05 완료 직후 실행 래퍼가 서버 한도 인자를 전달하지 못해 일시 중단됐다. 기존 기록을 유지한 채 인자 전달을 수정해 06부터 재개했다. 공유 노트북에는 수정 사항이 반영돼 있다.
- 원본 측정 스크립트가 없어 실험 절차를 재구성했다. 최적화와 입력이 달라 절대 수치가 다르다. 이 실험은 보고서 2~4장의 실험용 패치를 대상으로 하며 11장의 별도 제안 버전은 검증하지 않았다.

## 실험 02 · 32토큰 생성 시 초기 점유량

최대 길이 32,768에서 할당 직후 KV 캐시의 RAM 추정치는 1,021.4MiB에서 5.6MiB로 약 99.5% 감소했다. 원 보고서의 1,006MiB → 6.7MiB와 감소 방향이 같다. 이 비율은 KV 추정치에만 해당한다.

| 최대 토큰 수 | KV 전체 용량(MiB) | baseline 추정(MiB) | vattn 추정(MiB) |
|---:|---:|---:|---:|
| 2,048 | 64 | 60.4 | 3.8 |
| 4,096 | 128 | 124.4 | 5.4 |
| 8,192 | 256 | 252.2 | 1.3 |
| 16,384 | 512 | 508.0 | 4.2 |
| 32,768 | 1,024 | 1,021.4 | 5.6 |

- baseline은 패치 빌드에서 `LLAMA_KV_VMEM=0`, vattn은 같은 빌드에서 `LLAMA_KV_VMEM=1`이다. 원 보고서에서는 원본과 패치 빌드를 별도로 사용했다.
- 약 50ms 간격으로 읽은 프로세스의 익명 상주 메모리(RssAnon) 중 KV 할당 로그를 처음 감지한 표본을 `alloc`으로 기록했다. 각 조건의 중앙값에서 같은 방식의 `-c 256` 기준 중앙값(3회)을 뺐다. 기준은 baseline 79.07MiB, vattn 70.84MiB였다.
- 샘플링 시점과 다른 버퍼의 영향이 있다. 예를 들어 vattn의 8,192 조건에서 원시 alloc은 약 58~77MiB였다. 작은 추정치 간 차이는 신중하게 해석해야 한다. 음수가 나오면 측정 편차를 확인한다.
- 01은 Python mmap과 ctypes로 1GiB를 할당한 뒤 전체에 0을 쓰고 반환하는 동작을 재구성했다. 반환 후 페이지마다 첫 바이트를 읽었다. 원본 C 데모와 구현 언어 및 읽기 범위가 다르다.

## 실험 03 · 생성 길이에 따른 변화

FA를 켜고 4,096토큰을 생성했을 때 최대 KV 점유 추정치(3회 중앙값)는 baseline 1,021.5MiB, vattn 133.8MiB였다. 위 표의 초기 점유량과 달리 최대 점유량을 비교했다. 실제 데이터를 쓰면서 개선 방식의 RAM 점유도 늘어났다.

## 공유 파일

| 경로 | 내용 |
|---|---|
| [실행 노트북](notebooks/KV-Run-All.ipynb) | 전체 실행 코드와 진행 확인 셀. 실행 결과는 비워 둠 |
| [팀 실험용 패치](patches/vattn-kv-vmem.diff) | 기존 실험 환경에서 추출한 변경분. 3개 파일에 93줄 추가 |
| [측정 기록](results/measurements.csv) | 시점별·반복별 원자료에서 로컬 경로, 명령문, 모델 출력 본문 제외 |
| [조건별 중앙값](results/medians.csv) | 00·02·03·06·S2에서 성공한 회차의 중앙값 |
| [집계 스크립트](scripts/summarize.py) | Python 표준 라이브러리로 CSV 재생성 |

## 환경과 입력

- Linux aarch64, Lima VM, 커널 7.0.0-44, vCPU 4개, RAM 3,895MiB, 스왑 없음. THP madvise, overcommit_memory=0. systemd 사용자 서비스 및 cgroup v2 필요.
- Llama-3.2-1B-Instruct Q4_K_M, KV f16. 모델은 공유 파일에서 제외했다. 적절한 사용 권한이 있는 파일을 준비한다.
- 모델 SHA-256 `6f85a640a97cf2bf5b8e764087b1e83da0fdb51d7c9fab7d0fece9385611df83`
- WikiText-2의 wiki.test.raw SHA-256 `173c87a53759e0201f33e0ccf978e510c2042d7f2cb78229d9a50d79b9e7dd08`
- 원본 노트북과 동일한 프롬프트를 확보하지 못해 별도로 구성했다. 02·03 입력은 “Explain how a computer works in simple words.”이다. FA는 03에서 on/off를 구분한다.
- VM에서 native 빌드가 ARM SME/SVE2 관련 오류로 실패해 Release, GGML_NATIVE=OFF, armv8-a를 사용했다. 원 보고서와 속도와 기준 점유량을 직접 비교하기 어렵다. 일반 프로세스 2,700MiB, 서버 3,100MiB, 04·S1은 1,538MiB 한도를 적용한다.

## 새 Linux 환경에서 실행

아래 명령은 Git, CMake, C++ 컴파일러, curl, Python venv가 준비된 ARM64 Linux에서 이 README가 있는 폴더를 기준으로 한다. 기존 실험 폴더가 있는 경우 새로 복제하거나 패치를 다시 적용하지 않는다. 원본 llama.cpp와 모델의 라이선스를 따른다.

```bash
set -e
LAB="$HOME/kv-lab"
mkdir -p "$LAB/kv-study"
git clone https://github.com/ggml-org/llama.cpp.git "$LAB/llama.cpp-vmem"
git -C "$LAB/llama.cpp-vmem" checkout --detach 3b4d6ab3f79651935fba1dd93732f29022a7f5f5
git -C "$LAB/llama.cpp-vmem" apply --check "$PWD/patches/vattn-kv-vmem.diff"
git -C "$LAB/llama.cpp-vmem" apply "$PWD/patches/vattn-kv-vmem.diff"
cmake -S "$LAB/llama.cpp-vmem" -B "$LAB/llama.cpp-vmem/build" -DCMAKE_BUILD_TYPE=Release -DGGML_NATIVE=OFF -DGGML_CPU_ARM_ARCH=armv8-a
cmake --build "$LAB/llama.cpp-vmem/build" -j 2 --target llama-completion llama-perplexity llama-tokenize llama-bench llama-server
curl -fL https://huggingface.co/datasets/ggml-org/ci/resolve/main/wikitext-2-raw-v1.zip -o "$LAB/kv-study/wiki.zip"
python3 -m venv "$LAB/.venv"
"$LAB/.venv/bin/python" -m pip install notebook
cp notebooks/KV-Run-All.ipynb "$LAB/"
cd "$LAB"
# 모델을 ~/kv-lab/kv-lab-model.gguf 로 준비한 후 실행
test -f kv-lab-model.gguf
.venv/bin/jupyter notebook KV-Run-All.ipynb
```

1. 처음에는 **Run → Run All Cells**를 한 번 선택한다. 2단계에서 백그라운드 서비스가 시작된다.
2. 다시 접속할 때는 3단계 진행 확인 셀만 실행한다. 화면 갱신을 중단해도 서비스는 유지된다. VM과 호스트는 깨어 있어야 한다.
3. 의도적으로 메모리 한계를 시험하므로 04·S1·S2에서 실패할 수 있다. 전용 VM에서 실행하고, 중단하려면 먼저 현재 실험과 실행 중인 하위 서비스의 상태를 점검한다.

| 실험 | 조건 |
|---|---|
| 01 / 00 | 1GiB 페이지 반환 확인 / 빌드별 기준점 3회 |
| 02 | 2K~32K, 32토큰 생성, 5회 |
| 03 | 32K 고정, 128~4,096토큰 생성, FA on/off, 3회 |
| 04 | 64토큰 생성, 컨텍스트 시작 한도 탐색, 3회 |
| 05 / bench | 출력 6쌍, PPL 40청크, 속도 5회씩 3라운드 |
| 06 / S2 | 슬롯당 8K, 동시 64토큰 생성, 1~8슬롯 3회 및 16·32슬롯 1회 |
| S1 | 긴 입력 약 3.7K~14.5K와 8토큰 생성 |

## 결과 검증과 갱신

`peak`는 최대 RssAnon, `vm`은 최대 가상 주소 공간(MiB), `minflt`는 관측한 누적 minor fault 수, `tps`는 초당 토큰 수다. `kv_est_peak`와 `kv_est_alloc`은 각각 같은 시점의 기준값을 뺀 추정치다. 01의 각 행은 한 실험 안의 단계다. 05-match는 출력 비교 결과이며 bench-data는 세부 속도다.

공유된 데이터만으로 중앙값을 검산할 수 있다.

```bash
python3 scripts/summarize.py results/measurements.csv /tmp/kv-recheck
diff results/medians.csv /tmp/kv-recheck/medians.csv
```

추후 재실험을 마치면 해당 VM에서 다음과 같이 새 폴더에 내보낸다. FINISHED는 전체 순회 종료만 뜻한다. review.csv 및 개별 로그에서 FAILED, OOM, ERROR, MISMATCH를 확인한 뒤 표와 상태를 갱신한다. 로그·모델·토큰·원문 입력 파일은 커밋하지 않는다.

```bash
RUN="$HOME/kv-lab/kv-study/runs/실행폴더명"
test -f "$RUN/FINISHED" && python3 scripts/summarize.py "$RUN/records.jsonl" results-final
```


## 그래프 재생성

[그래프 코드](scripts/plots.py)는 results 폴더의 CSV를 사용한다. [팀 보고서 수치](results/s1-reference.csv)는 Report.md 4.5절에서 옮겼으며 마지막 OOM 행의 토큰 수는 근삿값이다. macOS에서는 기본 Apple SD Gothic Neo를 사용한다. Linux에서는 한글 글꼴 경로를 지정한다.

```bash
python3 -m pip install Pillow
# Linux 예시. 설치된 글꼴 경로에 맞게 수정한다.
# export KV_FONT=/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc
python3 scripts/plots.py
```

## 출처와 작업 범위

팀에서 구현한 실험용 패치를 [llama.cpp 기준 커밋](https://github.com/ggml-org/llama.cpp/commit/3b4d6ab3f79651935fba1dd93732f29022a7f5f5)에 적용해 로컬 Linux VM에서 재현했다. 팀의 원본 실험과 이번 재현 결과를 구분해 기록했다. 노트북 재구성, 집계 코드, 문서 및 그래프 작성에는 AI 도구를 활용했다. 모델 파일과 WikiText 원문은 포함하지 않는다.
