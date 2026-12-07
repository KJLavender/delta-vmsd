# Primary device save per section (5 ms checkpoints)

## idle: 1536 checkpoints, save 248 us, sections 91 us, rest (mostly CPU state sync) 156 us

| section | mean us | share of save |
|---|---:|---:|
| vmmouse/0 | 17.1 | 7% |
| 0000:00:01.3/piix4_pm/0 | 16.5 | 7% |
| cpu/0 | 11.9 | 5% |
| fdc/0 | 6.4 | 3% |
| 0000:00:03.0/virtio-net/0 | 6.0 | 2% |
| apic/0 | 3.1 | 1% |
| kvmclock/0 | 3.0 | 1% |
| 0000:00:01.1/ide/0 | 3.0 | 1% |
| i8259/0 | 2.0 | 1% |
| 0000:00:04.0/virtio-blk/0 | 1.9 | 1% |
| ioapic/0 | 1.9 | 1% |
| 0000:00:02.0/vga/0 | 1.5 | 1% |
| hpet/0 | 1.5 | 1% |
| i8254/0 | 1.4 | 1% |
| mc146818rtc/0 | 1.3 | 1% |

## memtier8: 1238 checkpoints, save 264 us, sections 98 us, rest (mostly CPU state sync) 166 us

| section | mean us | share of save |
|---|---:|---:|
| 0000:00:01.3/piix4_pm/0 | 17.5 | 7% |
| vmmouse/0 | 17.5 | 7% |
| cpu/0 | 12.7 | 5% |
| fdc/0 | 7.0 | 3% |
| 0000:00:03.0/virtio-net/0 | 6.5 | 2% |
| apic/0 | 3.3 | 1% |
| 0000:00:01.1/ide/0 | 3.3 | 1% |
| kvmclock/0 | 3.2 | 1% |
| i8259/0 | 2.1 | 1% |
| 0000:00:04.0/virtio-blk/0 | 2.1 | 1% |
| ioapic/0 | 2.1 | 1% |
| 0000:00:02.0/vga/0 | 1.7 | 1% |
| hpet/0 | 1.6 | 1% |
| i8254/0 | 1.5 | 1% |
| mc146818rtc/0 | 1.4 | 1% |

