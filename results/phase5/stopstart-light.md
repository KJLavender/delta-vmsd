# vm_stop / vm_start profile (5 ms checkpoints)

## idle
### primary
checkpoints 1499: measured downtime 1433 us, stop 751 us, start 190 us
vm_stop: pause vCPUs 141 us, notify 140 us, drain 4 us, flush 461 us
vm_start: prepare 12 us, notify 115 us, resume vCPUs 58 us
handlers on stop (mean us, top 8 of 7):
      73.6  kvmclock_vm_state_change  (n=1500)
      15.7  virtio_vmstate_change  (n=3000)
       3.6  kvm_pit_vm_state_change  (n=1500)
       2.4  net_vm_change_state_handler  (n=1500)
       0.3  virtio_blk_dma_restart_cb  (n=1500)
       0.1  cpu_update_state  (n=1500)
       0.1  ide_restart_cb  (n=3000)
handlers on start (mean us, top 8 of 7):
      53.8  kvmclock_vm_state_change  (n=1500)
      18.4  net_vm_change_state_handler  (n=1500)
       6.6  virtio_vmstate_change  (n=3000)
       3.6  kvm_pit_vm_state_change  (n=1500)
       2.0  ide_restart_cb  (n=3000)
       0.4  virtio_blk_dma_restart_cb  (n=1500)
       0.1  cpu_update_state  (n=1500)
virtio virtio-blk on stop: ioeventfd 19 us, set_status 0 us (n=1500)
virtio virtio-blk on start: ioeventfd 2 us, set_status 0 us (n=1500)
virtio virtio-net on stop: ioeventfd 5 us, set_status 1 us (n=1500)
virtio virtio-net on start: ioeventfd 6 us, set_status 1 us (n=1500)
KVM VM ioctls per checkpoint (over 1499 stops):
      34.5 us  KVM_IRQ_LINE_STATUS: 22.9 calls, 1.5 us each
      27.3 us  KVM_CLEAR_DIRTY_LOG: 14.0 calls, 2.0 us each
      14.0 us  KVM_GET_DIRTY_LOG: 18.0 calls, 0.8 us each
       3.8 us  KVM_GET_CLOCK: 2.0 calls, 1.9 us each
       2.6 us  0xc208ae62: 3.0 calls, 0.9 us each
       1.7 us  KVM_SET_CLOCK: 1.0 calls, 1.7 us each
       1.5 us  0x8070ae9f: 1.0 calls, 1.5 us each
       1.5 us  0x4070aea0: 1.0 calls, 1.5 us each
### secondary
vm_stop: pause vCPUs 110 us, notify 7815 us, drain 14 us, flush 22 us
vm_start: prepare 15 us, notify 463 us, resume vCPUs 40 us
handlers on stop (mean us, top 8 of 7):
    3849.2  virtio_vmstate_change  (n=3000)
      80.3  kvmclock_vm_state_change  (n=1500)
       3.1  kvm_pit_vm_state_change  (n=1500)
       2.4  net_vm_change_state_handler  (n=1500)
       0.3  virtio_blk_dma_restart_cb  (n=1500)
       0.1  cpu_update_state  (n=1500)
       0.1  ide_restart_cb  (n=3000)
handlers on start (mean us, top 8 of 971):
     195.9  virtio_vmstate_change  (n=2998)
      47.1  kvmclock_vm_state_change  (n=1499)
       3.9  kvm_pit_vm_state_change  (n=1499)
       1.4  0x7595812f7c8a  (n=1)
       1.0  net_vm_change_state_handler  (n=1499)
       0.9  ide_restart_cb  (n=2998)
       0.7  0x75958122bb12  (n=1)
       0.5  0x7595812e6134  (n=1)
virtio virtio-blk on stop: ioeventfd 7082 us, set_status 0 us (n=1500)
virtio virtio-blk on start: ioeventfd 356 us, set_status 0 us (n=1500)
virtio virtio-net on stop: ioeventfd 608 us, set_status 1 us (n=1500)
virtio virtio-net on start: ioeventfd 32 us, set_status 1 us (n=1500)
ioeventfd stop virtio-net: KVM update 592 us, cleanup 8 us (n=1500)
memory commits (ioeventfds only): mean 1873 us, n=5998
memory commits (flat view rebuild): mean 135 us, n=1499
virtio-blk stop: detach 21 us, KVM ioeventfd 6879 us, blk_drain 2 us, aio context 17 us, guest notifiers (irqfd) 159 us
KVM VM ioctls per checkpoint (over 1500 stops):
    7425.5 us  KVM_IOEVENTFD: 16.0 calls, 463.9 us each
     288.8 us  KVM_SET_GSI_ROUTING: 4.0 calls, 72.2 us each
     144.2 us  KVM_IRQFD: 4.0 calls, 36.0 us each
      64.0 us  KVM_CLEAR_DIRTY_LOG: 18.0 calls, 3.6 us each
      15.1 us  KVM_GET_DIRTY_LOG: 18.0 calls, 0.8 us each
      13.7 us  KVM_IRQ_LINE_STATUS: 13.4 calls, 1.0 us each
       9.9 us  0x8208ae63: 6.0 calls, 1.6 us each
       8.0 us  KVM_SIGNAL_MSI: 2.1 calls, 3.9 us each

## memtier8
### primary
checkpoints 1571: measured downtime 2493 us, stop 843 us, start 505 us
vm_stop: pause vCPUs 141 us, notify 225 us, drain 4 us, flush 468 us
vm_start: prepare 12 us, notify 431 us, resume vCPUs 57 us
handlers on stop (mean us, top 8 of 7):
      99.8  kvmclock_vm_state_change  (n=1570)
      64.8  net_vm_change_state_handler  (n=1570)
      12.8  virtio_vmstate_change  (n=3140)
       3.6  kvm_pit_vm_state_change  (n=1570)
       0.4  virtio_blk_dma_restart_cb  (n=1570)
       0.1  cpu_update_state  (n=1570)
       0.1  ide_restart_cb  (n=3140)
handlers on start (mean us, top 8 of 7):
     323.3  net_vm_change_state_handler  (n=1570)
      60.5  kvmclock_vm_state_change  (n=1570)
       7.7  virtio_vmstate_change  (n=3140)
       3.5  kvm_pit_vm_state_change  (n=1570)
       1.9  ide_restart_cb  (n=3140)
       0.4  virtio_blk_dma_restart_cb  (n=1570)
       0.1  cpu_update_state  (n=1570)
virtio virtio-blk on stop: ioeventfd 14 us, set_status 0 us (n=1570)
virtio virtio-blk on start: ioeventfd 2 us, set_status 0 us (n=1570)
virtio virtio-net on stop: ioeventfd 6 us, set_status 1 us (n=1570)
virtio virtio-net on start: ioeventfd 6 us, set_status 4 us (n=1570)
KVM VM ioctls per checkpoint (over 1570 stops):
     276.4 us  KVM_SIGNAL_MSI: 45.8 calls, 6.0 us each
     111.1 us  KVM_CLEAR_DIRTY_LOG: 14.0 calls, 7.9 us each
      28.7 us  KVM_IRQ_LINE_STATUS: 21.5 calls, 1.3 us each
      14.7 us  KVM_GET_DIRTY_LOG: 18.0 calls, 0.8 us each
       4.0 us  KVM_GET_CLOCK: 2.0 calls, 2.0 us each
       2.7 us  0xc208ae62: 3.0 calls, 0.9 us each
       1.8 us  KVM_SET_CLOCK: 1.0 calls, 1.8 us each
       1.5 us  0x8070ae9f: 1.0 calls, 1.5 us each
### secondary
vm_stop: pause vCPUs 116 us, notify 6316 us, drain 15 us, flush 27 us
vm_start: prepare 14 us, notify 553 us, resume vCPUs 41 us
handlers on stop (mean us, top 8 of 7):
    3071.0  virtio_vmstate_change  (n=3144)
     129.6  kvmclock_vm_state_change  (n=1572)
      10.5  net_vm_change_state_handler  (n=1572)
       3.2  kvm_pit_vm_state_change  (n=1572)
       0.3  virtio_blk_dma_restart_cb  (n=1572)
       0.1  cpu_update_state  (n=1572)
       0.1  ide_restart_cb  (n=3144)
handlers on start (mean us, top 8 of 999):
     238.7  virtio_vmstate_change  (n=3146)
      49.9  kvmclock_vm_state_change  (n=1573)
       4.0  kvm_pit_vm_state_change  (n=1573)
       1.0  ide_restart_cb  (n=3146)
       1.0  net_vm_change_state_handler  (n=1573)
       0.6  0x759581368f72  (n=1)
       0.6  0x7592d820b  (n=1)
       0.5  0x7595812d06aa  (n=1)
virtio virtio-blk on stop: ioeventfd 5466 us, set_status 0 us (n=1573)
virtio virtio-blk on start: ioeventfd 412 us, set_status 0 us (n=1573)
virtio virtio-net on stop: ioeventfd 673 us, set_status 1 us (n=1573)
virtio virtio-net on start: ioeventfd 32 us, set_status 30 us (n=1573)
ioeventfd stop virtio-net: KVM update 655 us, cleanup 9 us (n=1573)
memory commits (ioeventfds only): mean 1480 us, n=6290
memory commits (flat view rebuild): mean 137 us, n=1573
virtio-blk stop: detach 17 us, KVM ioeventfd 5246 us, blk_drain 2 us, aio context 18 us, guest notifiers (irqfd) 175 us
KVM VM ioctls per checkpoint (over 1572 stops):
    5847.2 us  KVM_IOEVENTFD: 16.0 calls, 365.4 us each
     340.8 us  KVM_SET_GSI_ROUTING: 4.0 calls, 85.2 us each
     158.0 us  KVM_IRQFD: 4.0 calls, 39.5 us each
      60.2 us  KVM_CLEAR_DIRTY_LOG: 18.0 calls, 3.3 us each
      27.7 us  KVM_SIGNAL_MSI: 9.0 calls, 3.1 us each
      15.9 us  KVM_GET_DIRTY_LOG: 18.0 calls, 0.9 us each
      14.6 us  KVM_IRQ_LINE_STATUS: 13.9 calls, 1.0 us each
       9.6 us  0x8208ae63: 6.0 calls, 1.6 us each

