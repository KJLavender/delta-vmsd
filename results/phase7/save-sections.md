# Primary device save per section (5 ms checkpoints)

## idle: 1253 checkpoints, save 646 us, sections 487 us, rest (mostly CPU state sync) 159 us

| section | mean us | share of save |
|---|---:|---:|
| 0000:00:03.0/virtio-net/0 | 204.4 | 32% |
| 0000:00:04.0/virtio-blk/0 | 198.7 | 31% |
| vmmouse/0 | 17.0 | 3% |
| 0000:00:01.3/piix4_pm/0 | 16.5 | 3% |
| cpu/0 | 11.9 | 2% |
| fdc/0 | 6.6 | 1% |
| kvmclock/0 | 3.1 | 0% |
| apic/0 | 3.0 | 0% |
| 0000:00:01.1/ide/0 | 2.9 | 0% |
| i8259/0 | 2.0 | 0% |
| ioapic/0 | 1.9 | 0% |
| hpet/0 | 1.6 | 0% |
| 0000:00:02.0/vga/0 | 1.6 | 0% |
| i8254/0 | 1.4 | 0% |
| mc146818rtc/0 | 1.3 | 0% |

## memtier8: 1222 checkpoints, save 660 us, sections 493 us, rest (mostly CPU state sync) 167 us

| section | mean us | share of save |
|---|---:|---:|
| 0000:00:03.0/virtio-net/0 | 205.3 | 31% |
| 0000:00:04.0/virtio-blk/0 | 200.9 | 30% |
| 0000:00:01.3/piix4_pm/0 | 17.3 | 3% |
| vmmouse/0 | 17.1 | 3% |
| cpu/0 | 12.4 | 2% |
| fdc/0 | 6.6 | 1% |
| apic/0 | 3.2 | 0% |
| kvmclock/0 | 3.2 | 0% |
| 0000:00:01.1/ide/0 | 3.0 | 0% |
| i8259/0 | 2.1 | 0% |
| ioapic/0 | 1.9 | 0% |
| hpet/0 | 1.6 | 0% |
| 0000:00:02.0/vga/0 | 1.6 | 0% |
| i8254/0 | 1.5 | 0% |
| mc146818rtc/0 | 1.5 | 0% |

