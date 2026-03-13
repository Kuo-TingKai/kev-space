# Rocket Avionics SITL

可執行的航電系統軟體在環（SITL）專案，整合電控、電源、感測與通訊，對應 `kev-space.md` 中的架構與流程。

## 專案結構

```
rocket-avionics-sitl/
├── firmware/
│   ├── src/
│   │   ├── main.c       # 電控、電源、遙測、CRC16
│   │   └── startup.s    # ARM Cortex-M3 向量表與啟動碼
│   └── linker.ld        # 記憶體配置 (FLASH/RAM)
├── simulation/
│   ├── avionics_sim.py  # 純 Python 航電邏輯模擬（無 QEMU 時可測）
│   └── bridge.py        # 物理/遙測橋接（可擴充 RocketPy）
├── tests/
│   ├── autotest_suite.py   # 自動化測試（開機、ARM、緊急、安全邏輯）
│   └── fault_injection.py  # 故障注入測試
├── Makefile
├── run_tests_with_sim.sh   # 僅用 Python 跑測試
└── README.md
```

## 執行方式

### 方式一：僅用 Python（不需 ARM 工具鏈與 QEMU）

1. 啟動模擬器（會佔用 5555 port）：
   ```bash
   python3 simulation/avionics_sim.py
   ```
2. 另開終端執行測試：
   ```bash
   python3 tests/autotest_suite.py
   ```
   或一鍵執行：
   ```bash
   chmod +x run_tests_with_sim.sh && ./run_tests_with_sim.sh
   ```

### 方式二：完整 SITL（QEMU + 韌體）

1. 安裝工具鏈與 QEMU（例：macOS）：
   ```bash
   brew install arm-none-eabi-gcc qemu
   ```
2. 編譯韌體：
   ```bash
   make
   ```
3. 啟動 QEMU（UART 轉 tcp:127.0.0.1:5555）：
   ```bash
   make qemu
   ```
4. 另開終端執行測試：
   ```bash
   python3 tests/autotest_suite.py
   ```

## 通訊協定

- **地面指令（ASCII）**：`A` 或 `S` = ARM，`X` = 緊急關閉。
- **遙測封包**：`0x7E` + `<accel_z: h 0.01G><voltage: H 0.01V><state: I><crc16: H>`（小端序），CRC16-CCITT 對前 8 位元組計算。韌體使用定點整數，不依賴軟體浮點。

## 狀態機

- `IDLE (0)` → 收到 `A`/`S` → `ARMED (1)`
- `ARMED (1)` → 加速度 > 2.0G → `LIFTOFF (2)`
- 任意狀態收到 `X` 或電壓 < 10.5V 或感測器超範圍 → `EMERGENCY (3)`，並執行負載切除（Rail2）。

## 技術要點（對應 kev-space.md）

- **電控**：狀態機、發射偵測、感測器故障進入 EMERGENCY。
- **電源**：電壓監控、低壓負載切除（Load Shedding）。
- **通訊**：自訂封包格式與 CRC16 校驗。
- **感測**：加速度閾值與超範圍處理（Fail-safe）。
- **自動測試**：unittest 連線 UART、送指令、解析遙測並斷言。

## 授權與出處

專案邏輯與術語對應 `kev-space.md` 討論之航太 SITL、QEMU、RocketPy 整合與自動化測試流程。
