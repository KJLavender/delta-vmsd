# vm_stop / vm_start profile (5 ms checkpoints)

## idle
### primary
checkpoints 1422: measured downtime 1919 us, stop 2026 us, start 573 us
vm_stop: pause vCPUs 140 us, notify 1394 us, drain 3 us, flush 483 us
vm_start: prepare 12 us, notify 498 us, resume vCPUs 57 us
handlers on stop (mean us, top 8 of 7):
     641.2  virtio_vmstate_change  (n=2846)
      75.7  kvmclock_vm_state_change  (n=1423)
       3.1  kvm_pit_vm_state_change  (n=1423)
       2.6  net_vm_change_state_handler  (n=1423)
       0.4  virtio_blk_dma_restart_cb  (n=1423)
       0.1  cpu_update_state  (n=1423)
       0.1  ide_restart_cb  (n=2846)
handlers on start (mean us, top 8 of 7):
     194.6  virtio_vmstate_change  (n=2846)
      57.2  kvmclock_vm_state_change  (n=1423)
      18.9  net_vm_change_state_handler  (n=1423)
       3.7  kvm_pit_vm_state_change  (n=1423)
       2.2  ide_restart_cb  (n=2846)
       0.3  virtio_blk_dma_restart_cb  (n=1423)
       0.1  cpu_update_state  (n=1423)
virtio virtio-blk on stop: ioeventfd 671 us, set_status 0 us (n=1423)
virtio virtio-blk on start: ioeventfd 348 us, set_status 0 us (n=1423)
virtio virtio-net on stop: ioeventfd 606 us, set_status 1 us (n=1423)
virtio virtio-net on start: ioeventfd 36 us, set_status 1 us (n=1423)
ioeventfd stop virtio-net: KVM update 590 us, cleanup 8 us (n=1423)
memory commits (ioeventfds only): mean 274 us, n=5692
virtio-blk stop: detach 19 us, KVM ioeventfd 486 us, blk_drain 6 us, aio context 3 us, guest notifiers (irqfd) 155 us
KVM VM ioctls per checkpoint (over 1422 stops):
    1029.6 us  KVM_IOEVENTFD: 16.0 calls, 64.3 us each
     286.8 us  KVM_SET_GSI_ROUTING: 4.0 calls, 71.7 us each
     139.8 us  KVM_IRQFD: 4.0 calls, 34.9 us each
      32.6 us  KVM_IRQ_LINE_STATUS: 21.6 calls, 1.5 us each
      30.9 us  KVM_CLEAR_DIRTY_LOG: 14.0 calls, 2.2 us each
      15.0 us  KVM_GET_DIRTY_LOG: 18.0 calls, 0.8 us each
       3.9 us  KVM_GET_CLOCK: 2.0 calls, 1.9 us each
       2.7 us  0xc208ae62: 3.0 calls, 0.9 us each
### secondary
vm_stop: pause vCPUs 119 us, notify 6456 us, drain 15 us, flush 20 us
vm_start: prepare 15 us, notify 467 us, resume vCPUs 40 us
handlers on stop (mean us, top 8 of 7):
    3170.4  virtio_vmstate_change  (n=2848)
      82.0  kvmclock_vm_state_change  (n=1424)
       3.0  kvm_pit_vm_state_change  (n=1424)
       2.8  net_vm_change_state_handler  (n=1424)
       0.3  virtio_blk_dma_restart_cb  (n=1424)
       0.1  cpu_update_state  (n=1424)
       0.0  ide_restart_cb  (n=2848)
handlers on start (mean us, top 8 of 1004):
     197.1  virtio_vmstate_change  (n=2848)
      48.4  kvmclock_vm_state_change  (n=1424)
       4.0  kvm_pit_vm_state_change  (n=1424)
       1.0  ide_restart_cb  (n=2848)
       1.0  net_vm_change_state_handler  (n=1424)
       0.5  0x759f19842384  (n=1)
       0.5  0x759f199d6952  (n=1)
       0.5  0x759f199c97ab  (n=1)
virtio virtio-blk on stop: ioeventfd 5726 us, set_status 0 us (n=1424)
virtio virtio-blk on start: ioeventfd 358 us, set_status 0 us (n=1424)
virtio virtio-net on stop: ioeventfd 610 us, set_status 1 us (n=1424)
virtio virtio-net on start: ioeventfd 32 us, set_status 1 us (n=1424)
ioeventfd stop virtio-net: KVM update 593 us, cleanup 8 us (n=1424)
memory commits (ioeventfds only): mean 1534 us, n=5696
memory commits (flat view rebuild): mean 129 us, n=1424
virtio-blk stop: detach 21 us, KVM ioeventfd 5526 us, blk_drain 2 us, aio context 17 us, guest notifiers (irqfd) 159 us
KVM VM ioctls per checkpoint (over 1424 stops):
    6067.3 us  KVM_IOEVENTFD: 16.0 calls, 379.2 us each
     289.0 us  KVM_SET_GSI_ROUTING: 4.0 calls, 72.2 us each
     143.3 us  KVM_IRQFD: 4.0 calls, 35.8 us each
      78.0 us  KVM_CLEAR_DIRTY_LOG: 18.0 calls, 4.3 us each
      15.9 us  KVM_IRQ_LINE_STATUS: 14.6 calls, 1.1 us each
      15.4 us  KVM_GET_DIRTY_LOG: 18.0 calls, 0.9 us each
      11.4 us  KVM_SIGNAL_MSI: 2.8 calls, 4.1 us each
       9.6 us  0x8208ae63: 6.0 calls, 1.6 us each

## memtier8
### primary
checkpoints 1454: measured downtime 2885 us, stop 1982 us, start 814 us
vm_stop: pause vCPUs 134 us, notify 1366 us, drain 2 us, flush 474 us
vm_start: prepare 12 us, notify 738 us, resume vCPUs 58 us
handlers on stop (mean us, top 8 of 7):
     575.3  virtio_vmstate_change  (n=2908)
      94.5  kvmclock_vm_state_change  (n=1454)
      87.1  net_vm_change_state_handler  (n=1454)
       2.9  kvm_pit_vm_state_change  (n=1454)
       0.4  virtio_blk_dma_restart_cb  (n=1454)
       0.1  cpu_update_state  (n=1454)
       0.1  ide_restart_cb  (n=2908)
handlers on start (mean us, top 8 of 7):
     295.8  net_vm_change_state_handler  (n=1454)
     176.3  virtio_vmstate_change  (n=2908)
      58.2  kvmclock_vm_state_change  (n=1454)
       3.6  kvm_pit_vm_state_change  (n=1454)
       1.9  ide_restart_cb  (n=2908)
       0.3  virtio_blk_dma_restart_cb  (n=1454)
       0.1  cpu_update_state  (n=1454)
virtio virtio-blk on stop: ioeventfd 641 us, set_status 0 us (n=1454)
virtio virtio-blk on start: ioeventfd 310 us, set_status 0 us (n=1454)
virtio virtio-net on stop: ioeventfd 505 us, set_status 1 us (n=1454)
virtio virtio-net on start: ioeventfd 34 us, set_status 5 us (n=1454)
ioeventfd stop virtio-net: KVM update 489 us, cleanup 7 us (n=1454)
memory commits (ioeventfds only): mean 247 us, n=5814
virtio-blk stop: detach 14 us, KVM ioeventfd 484 us, blk_drain 4 us, aio context 3 us, guest notifiers (irqfd) 134 us
KVM VM ioctls per checkpoint (over 1454 stops):
     929.8 us  KVM_IOEVENTFD: 16.0 calls, 58.2 us each
     260.0 us  KVM_SIGNAL_MSI: 42.9 calls, 6.1 us each
     253.8 us  KVM_SET_GSI_ROUTING: 4.0 calls, 63.5 us each
     120.5 us  KVM_IRQFD: 4.0 calls, 30.1 us each
     108.4 us  KVM_CLEAR_DIRTY_LOG: 14.0 calls, 7.8 us each
      28.7 us  KVM_IRQ_LINE_STATUS: 21.1 calls, 1.4 us each
      15.2 us  KVM_GET_DIRTY_LOG: 18.0 calls, 0.8 us each
       3.9 us  KVM_GET_CLOCK: 2.0 calls, 1.9 us each
### secondary
vm_stop: pause vCPUs 120 us, notify 5851 us, drain 15 us, flush 34 us
vm_start: prepare 14 us, notify 570 us, resume vCPUs 41 us
handlers on stop (mean us, top 8 of 7):
    2832.2  virtio_vmstate_change  (n=2906)
     132.2  kvmclock_vm_state_change  (n=1453)
      12.9  net_vm_change_state_handler  (n=1453)
       3.2  kvm_pit_vm_state_change  (n=1453)
       0.4  virtio_blk_dma_restart_cb  (n=1453)
       0.1  cpu_update_state  (n=1453)
       0.1  ide_restart_cb  (n=2906)
handlers on start (mean us, top 8 of 1026):
     245.5  virtio_vmstate_change  (n=2908)
      53.4  kvmclock_vm_state_change  (n=1454)
       4.0  kvm_pit_vm_state_change  (n=1454)
       1.2  ide_restart_cb  (n=2908)
       0.9  net_vm_change_state_handler  (n=1454)
       0.5  0x759f199f05f2  (n=1)
       0.5  0x759f199f1034  (n=1)
       0.5  0x759f198b9c4b  (n=1)
virtio virtio-blk on stop: ioeventfd 4991 us, set_status 0 us (n=1453)
virtio virtio-blk on start: ioeventfd 426 us, set_status 0 us (n=1454)
virtio virtio-net on stop: ioeventfd 668 us, set_status 1 us (n=1453)
virtio virtio-net on start: ioeventfd 33 us, set_status 29 us (n=1454)
ioeventfd stop virtio-net: KVM update 651 us, cleanup 8 us (n=1454)
memory commits (ioeventfds only): mean 1361 us, n=5814
memory commits (flat view rebuild): mean 133 us, n=1453
virtio-blk stop: detach 17 us, KVM ioeventfd 4774 us, blk_drain 2 us, aio context 18 us, guest notifiers (irqfd) 174 us
KVM VM ioctls per checkpoint (over 1454 stops):
    5367.3 us  KVM_IOEVENTFD: 16.0 calls, 335.6 us each
     351.5 us  KVM_SET_GSI_ROUTING: 4.0 calls, 87.9 us each
     156.6 us  KVM_IRQFD: 4.0 calls, 39.2 us each
      62.8 us  KVM_CLEAR_DIRTY_LOG: 18.0 calls, 3.5 us each
      32.3 us  KVM_SIGNAL_MSI: 10.7 calls, 3.0 us each
      15.7 us  KVM_GET_DIRTY_LOG: 18.0 calls, 0.9 us each
      15.0 us  KVM_IRQ_LINE_STATUS: 14.5 calls, 1.0 us each
       9.4 us  0x8208ae63: 6.0 calls, 1.6 us each

