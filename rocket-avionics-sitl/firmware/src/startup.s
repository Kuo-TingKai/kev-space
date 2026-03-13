/**
 * Startup code for ARM Cortex-M3 (QEMU lm3s6965evb)
 * Vector table and reset handler: init .data, .bss, then call main
 */
.syntax unified
.cpu cortex-m3
.thumb

.global vtable
.global reset_handler

.section .vectors
vtable:
    .word _estack
    .word reset_handler
    .word nmi_handler
    .word hard_fault_handler
    .word 0, 0, 0, 0, 0, 0, 0
    .word svc_handler
    .word 0, 0
    .word pendsv_handler
    .word systick_handler
    .word uart0_handler

.section .text
.thumb_func
nmi_handler:
hard_fault_handler:
svc_handler:
pendsv_handler:
    b .

.thumb_func
systick_handler:
    b SysTick_Handler

.thumb_func
uart0_handler:
    b UART0_Handler

.thumb_func
reset_handler:
    ldr r0, =_sdata
    ldr r1, =_edata
    ldr r2, =_sidata
copy_data_loop:
    cmp r0, r1
    bge copy_data_done
    ldr r3, [r2], #4
    str r3, [r0], #4
    b copy_data_loop
copy_data_done:
    ldr r0, =_sbss
    ldr r1, =_ebss
    movs r2, #0
zero_bss_loop:
    cmp r0, r1
    bge zero_bss_done
    str r2, [r0], #4
    b zero_bss_loop
zero_bss_done:
    bl main
    b .
