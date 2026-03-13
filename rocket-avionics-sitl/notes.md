# 專案模組概念筆記

各模組的相關概念與設計說明，便於維護與擴充。

---

## 一、韌體模組 (firmware)

### 1.1 main.c — 航電核心邏輯

**概念要點：**

- **目標平台**：ARM Cortex-M3，無硬體浮點單元（FPU），故採用**定點整數**運算，避免連結 libgcc 軟體浮點、提升可攜性。
- **定點格式**：電壓以 0.01V 為單位（如 1200 = 12.00V）、加速度以 0.01G 為單位（如 200 = 2.0G），臨界值以整數常數定義（如 `BATT_CRITICAL = 1050`）。
- **狀態機**：IDLE → ARMED（收到 'A'/'S'）→ LIFTOFF（加速度 > 2.0G）或 EMERGENCY（收到 'X'、低電壓、或感測器超範圍）。無「回到 IDLE」指令，符合簡化安全邏輯。
- **電源管理（Load Shedding）**：當匯流排電壓低於臨界值時關閉非必要負載（如 Rail 2），並切換至 EMERGENCY，確保關鍵功能優先。
- **通訊協定**：封包格式為 `0x7E` + 遙測結構（accel_z、voltage、state、crc），CRC16-CCITT 對前 8 位元組計算，確保傳輸完整性。
- **UART 輪詢**：因 QEMU 可能未完整模擬 UART 中斷，在 SysTick 內輪詢 UART RX，讀取地面站指令（'A'/'S'/'X'）。
- **SysTick**：約 10ms 週期觸發，依序執行指令輪詢、電源任務、飛控任務、遙測發送，形成簡單的週期性任務排程。

**暫存器對應（QEMU Stellaris LM3S6965）：**

- UART0 資料/旗標、SysTick 控制/重載，以記憶體對應 I/O（MMIO）方式存取，位址與晶片手冊一致。

---

### 1.2 startup.s — 啟動與向量表

**概念要點：**

- **向量表（Vector Table）**：放在 `.vectors` 段，第一筆為初始堆疊指標（`_estack`），第二筆為 reset 處理函式，其後為 NMI、HardFault、SysTick、UART0 等中斷入口。Cortex-M3 依異常/中斷編號跳轉至對應位址。
- **Reset Handler**：上電後 CPU 從 reset 向量進入，依序執行：將 `.data` 從 Flash 複製到 RAM、將 `.bss` 清零、再呼叫 C 的 `main()`。確保 C 程式執行前全域變數與 BSS 已正確初始化。
- **Thumb 指令集**：使用 `.thumb` / `.thumb_func`，程式碼為 16 位元 Thumb 指令，符合 Cortex-M 預設執行模式。
- **未實作之中斷**：NMI、HardFault、SVC、PendSV 等以 `b .` 無限迴圈佔位，可依需求改為呼叫 C 處理函式。

---

### 1.3 linker.ld — 記憶體配置

**概念要點：**

- **MEMORY**：定義 Flash（0x00000000, 256K）與 RAM（0x20000000, 64K），對應 QEMU lm3s6965evb 的記憶體映射。
- **SECTIONS**：`.text`（含向量表與程式碼）置於 Flash；`.data` 在 Flash 有備份、執行時複製到 RAM；`.bss` 僅在 RAM 並由 startup 清零；可選的 `.stack_dummy` 保留堆疊空間。
- **KEEP(*(.vectors))**：避免連結器將未直接參照的向量表段移除，確保開機與中斷跳轉正確。
- **ENTRY(reset_handler)**：指定程式進入點為組合語言的 reset_handler。

---

## 二、模擬模組 (simulation)

### 2.1 avionics_sim.py — 純 Python 航電邏輯模擬

**概念要點：**

- **用途**：在不安裝 ARM 工具鏈與 QEMU 的情況下，以相同狀態機與協定提供「虛擬航電」，供自動測試連線使用。
- **與韌體對齊**：狀態（IDLE/ARMED/LIFTOFF/EMERGENCY）、低電壓負載切除、感測器超範圍進入 EMERGENCY、遙測封包格式（0x7E + `<hHIH>` + CRC16）與韌體一致。
- **單一客戶端**：一次只接受一個 TCP 連線（listen(1)），連線後先送開機字串再進入 100Hz 遙測迴圈，適合單一測試行程使用。
- **執行緒安全**：以 `threading.Lock` 保護狀態與感測器數值，若未來擴充為多執行緒讀寫可保持一致性。

---

### 2.2 bridge.py — 物理／遙測橋接

**概念要點：**

- **定位**：SITL 中「物理引擎」與「韌體」之間的橋接層；目前為 stub，僅連線並以固定時間步長運行，尚未將模擬的 accel/voltage 注入韌體。
- **可擴充**：可接上 RocketPy 等 6-DOF 物理引擎，依時間步長計算加速度、電壓，再依協定組封包送給韌體（需韌體端支援從 UART 接收感測資料）。
- **簡單物理**：內建 `simple_physics(t)` 示範推力段與滑行段之加速度與電壓衰減，供日後對接或除錯參考。

---

## 三、測試模組 (tests)

### 3.1 autotest_suite.py — 自動化測試

**概念要點：**

- **連線對象**：透過 TCP 連至 127.0.0.1:5555，可為 QEMU 虛擬 UART 或 Python 模擬器，測試腳本不區分後端。
- **開機驗證（test_00_boot）**：接受「含 AVIONICS_SYSTEM_BOOT_OK」或「至少一筆合法 0x7E 遙測」，以兼顧 QEMU 先送遙測、Python 先送開機字串兩種情況。
- **狀態驗證**：送 'A' 後預期 ARMED(1)、送 'X' 後先丟一包再取一包再斷言 EMERGENCY(3)，避免讀到舊封包。若未先 ARM 即送 'L'，應不會變成 LIFTOFF(2)。
- **IDLE 測試（test_01）**：若後端已非 IDLE（如上次測試留下 EMERGENCY），則 skip 並提示重啟 QEMU，避免誤判為失敗。
- **協定對齊**：使用與韌體相同的 `struct "<hHIH">` 解碼遙測，並以 `/100.0` 還原為浮點供斷言或日後擴充。

---

### 3.2 fault_injection.py — 故障注入

**概念要點：**

- **目的**：驗證韌體在異常輸入下的反應（如感測器數值超範圍時是否進入 EMERGENCY 並回報 CRITICAL）。
- **目前限制**：韌體之加速度／電壓為內部變數，未從 UART 接收感測封包，故本腳本送出的封包不會直接改變韌體狀態；需搭配能注入感測值的橋接或模擬器才有完整效果。
- **CRC16**：與韌體相同之 CCITT 演算法，封包格式可與遙測一致，方便日後擴充為真實注入介面。

---

## 四、建置與執行

### 4.1 Makefile

**概念要點：**

- **交叉編譯**：使用 `arm-none-eabi-gcc` / `arm-none-eabi-as`，產出 Cortex-M3 之 elf/bin，不連結標準庫（`-nostdlib`），僅依賴 linker.ld 與 startup 提供之進入點與記憶體配置。
- **qemu 目標**：以 `-kernel avionics.elf` 將韌體載入模擬器，等同燒錄後從 reset 執行；`-serial tcp:...5555,server,nowait` 將虛擬 UART 轉成 TCP 伺服端，供本機測試連線。
- **report_size**：編譯後顯示 text/data/bss，便於掌握資源使用。

### 4.2 run_tests_with_sim.sh

**概念要點：**

- **一鍵測試**：背景啟動 Python 模擬器（佔用 5555），短暫延遲後執行 autotest_suite.py，結束後關閉模擬器，適合無 QEMU 環境或快速回歸測試。

---

## 五、名詞對照

| 英文 | 說明 |
|------|------|
| SITL | Software-In-The-Loop，軟體在環測試 |
| Load Shedding | 負載切除：低電壓時關閉非必要負載 |
| CRC16-CCITT | 常用之 16 位元循環冗餘校驗，多項式 0x1021 |
| SysTick | ARM Cortex-M 內建之系統滴答計時器，常用於週期任務或 RTOS 心跳 |
| Vector Table | 中斷／異常入口位址表，Cortex-M 從記憶體起始處讀取 |
| Fixed-point | 定點數：以整數表示小數，如 0.01V、0.01G 單位 |
