# Rocket Avionics SITL - Build and run (ARM Cortex-M3, QEMU)
CC       = arm-none-eabi-gcc
AS       = arm-none-eabi-as
OBJCOPY  = arm-none-eabi-objcopy
OBJDUMP  = arm-none-eabi-objdump
SIZE     = arm-none-eabi-size

TARGET   = avionics
LDSCRIPT = firmware/linker.ld
SRCS     = firmware/src/main.c
ASMS     = firmware/src/startup.s
OBJS     = firmware/src/main.o firmware/src/startup.o

CFLAGS   = -mcpu=cortex-m3 -mthumb -Wall -Wextra -g -O2 -ffreestanding -I firmware
ASFLAGS  = -mcpu=cortex-m3 -mthumb
LDFLAGS  = -T $(LDSCRIPT) -nostdlib -Wl,--gc-sections

.PHONY: all clean qemu run report_size

all: $(TARGET).elf $(TARGET).bin report_size

$(TARGET).elf: $(OBJS)
	@echo "[LINK] $@"
	$(CC) $(CFLAGS) $(LDFLAGS) $(OBJS) -o $@

firmware/src/%.o: firmware/src/%.c
	@echo "[CC] $<"
	$(CC) $(CFLAGS) -c $< -o $@

firmware/src/%.o: firmware/src/%.s
	@echo "[AS] $<"
	$(AS) $(ASFLAGS) $< -o $@

$(TARGET).bin: $(TARGET).elf
	$(OBJCOPY) -O binary $< $@

report_size: $(TARGET).elf
	@echo "--- Memory usage ---"
	$(SIZE) $(TARGET).elf

qemu: $(TARGET).elf
	@echo "[QEMU] Starting avionics (UART on tcp:127.0.0.1:5555)"
	qemu-system-arm -M lm3s6965evb -nographic -kernel $(TARGET).elf \
		-serial tcp:127.0.0.1:5555,server,nowait

run: all
	@echo "Build OK. Run 'make qemu' in one terminal, then 'python tests/autotest_suite.py' in another."

clean:
	rm -f firmware/src/*.o $(TARGET).elf $(TARGET).bin *.map
