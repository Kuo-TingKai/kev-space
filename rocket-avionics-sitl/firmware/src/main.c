/**
 * Rocket Avionics SITL - Integrated flight control, power, telemetry
 * Target: ARM Cortex-M3 (QEMU lm3s6965evb)
 * Uses fixed-point (integer) math to avoid soft-float libgcc dependency.
 */
#include <stdint.h>
#include <stdbool.h>

#define UART0_DR          (*((volatile uint32_t *)0x4000C000))
#define UART0_FR          (*((volatile uint32_t *)0x4000C018))
#define SYS_TICK_CTRL     (*((volatile uint32_t *)0xE000E010))
#define SYS_TICK_RELOAD   (*((volatile uint32_t *)0xE000E014))

#define PKT_HEADER        0x7E
#define TOTAL_RAILS      3

/* Fixed-point: voltage in 0.01V (1050 = 10.50V), accel in 0.01G (200 = 2.0G) */
#define BATT_CRITICAL     1050u
#define ACCEL_LIFTOFF    200
#define ACCEL_FAULT_MAX  2000

typedef enum { SYS_IDLE = 0, SYS_ARMED, SYS_LIFTOFF, SYS_EMERGENCY } SystemState_t;

typedef struct {
    int16_t accel_z;   /* 0.01G */
    uint16_t voltage;  /* 0.01V */
    uint32_t state;
    uint16_t crc;
} __attribute__((packed)) Telemetry_t;

typedef struct {
    bool is_active;
    uint8_t priority;
} PowerRail_t;

volatile SystemState_t g_state = SYS_IDLE;
volatile uint16_t g_bus_voltage = 1200u;  /* 12.00V */
volatile int16_t g_accel_z = 0;

PowerRail_t pdu[TOTAL_RAILS] = {
    { true, 0 },
    { true, 1 },
    { true, 2 }
};

void SysTick_Handler(void);
void UART0_Handler(void);

static void uart_send_char(char c)
{
    while (UART0_FR & (1 << 5)) { }
    UART0_DR = (uint32_t)(unsigned char)c;
}

void uart_send_string(const char *s)
{
    while (*s) uart_send_char(*s++);
}

uint16_t calculate_crc16(const uint8_t *data, uint16_t len)
{
    uint16_t crc = 0xFFFF;
    for (uint16_t i = 0; i < len; i++) {
        crc ^= (uint16_t)data[i] << 8;
        for (uint8_t j = 0; j < 8; j++) {
            if (crc & 0x8000)
                crc = (crc << 1) ^ 0x1021;
            else
                crc = crc << 1;
        }
    }
    return crc;
}

static void power_management_task(void)
{
    if (g_bus_voltage < BATT_CRITICAL) {
        if (pdu[2].is_active) {
            pdu[2].is_active = false;
            uart_send_string("EVENT:LOAD_SHED_RAIL2\n");
        }
        g_state = SYS_EMERGENCY;
    }
}

static void telemetry_task(void)
{
    Telemetry_t packet;
    packet.accel_z = g_accel_z;
    packet.voltage = g_bus_voltage;
    packet.state = (uint32_t)g_state;
    packet.crc = 0;
    packet.crc = calculate_crc16((const uint8_t *)&packet, sizeof(packet) - 2);

    uart_send_char((char)PKT_HEADER);
    const uint8_t *ptr = (const uint8_t *)&packet;
    for (unsigned int i = 0; i < (unsigned int)sizeof(Telemetry_t); i++)
        uart_send_char((char)ptr[i]);
}

static void flight_control_task(void)
{
    if (g_accel_z > ACCEL_FAULT_MAX || g_accel_z < -ACCEL_FAULT_MAX) {
        if (g_state == SYS_LIFTOFF) {
            g_state = SYS_EMERGENCY;
            uart_send_string("CRITICAL: SENSOR_FAULT_ABORT_SEQUENCE\n");
        }
        return;
    }
    switch (g_state) {
        case SYS_ARMED:
            if (g_accel_z > ACCEL_LIFTOFF) {
                g_state = SYS_LIFTOFF;
                uart_send_string("EVENT:LIFTOFF_DETECTED\n");
            }
            break;
        case SYS_LIFTOFF:
            break;
        default:
            break;
    }
}

static void poll_uart_command(void)
{
    if (UART0_FR & (1 << 4)) return;
    char cmd = (char)(UART0_DR & 0xFF);
    if (cmd == 'A' || cmd == 'S') g_state = SYS_ARMED;
    if (cmd == 'X') g_state = SYS_EMERGENCY;
}

void SysTick_Handler(void)
{
    poll_uart_command();
    power_management_task();
    flight_control_task();
    telemetry_task();
}

void UART0_Handler(void)
{
    (void)(UART0_DR & 0xFF);
}

int main(void)
{
    SYS_TICK_RELOAD = 160000;
    SYS_TICK_CTRL = 0x07;

    uart_send_string("AVIONICS_SYSTEM_BOOT_OK\n");

    for (;;) {
        __asm volatile ("wfi");
    }
}
