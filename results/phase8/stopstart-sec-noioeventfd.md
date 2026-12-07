# vm_stop / vm_start profile (5 ms checkpoints)

## idle
### primary
checkpoints 3995: measured downtime 1095 us, stop 297 us, start 200 us
vm_stop: pause vCPUs 141 us, notify 145 us, drain 9 us, flush 0 us
vm_start: prepare 12 us, notify 123 us, resume vCPUs 59 us
handlers on stop (mean us, top 8 of 7):
      75.7  kvmclock_vm_state_change  (n=3994)
      16.4  virtio_vmstate_change  (n=7988)
       3.6  kvm_pit_vm_state_change  (n=3994)
       2.9  net_vm_change_state_handler  (n=3994)
       0.4  virtio_blk_dma_restart_cb  (n=3994)
       0.1  cpu_update_state  (n=3994)
       0.0  ide_restart_cb  (n=7988)
handlers on start (mean us, top 8 of 7):
      56.5  kvmclock_vm_state_change  (n=3994)
      19.3  net_vm_change_state_handler  (n=3994)
       6.9  virtio_vmstate_change  (n=7988)
       3.8  kvm_pit_vm_state_change  (n=3994)
       2.1  ide_restart_cb  (n=7988)
       0.5  virtio_blk_dma_restart_cb  (n=3994)
       0.1  cpu_update_state  (n=3994)
virtio virtio-blk on stop: ioeventfd 21 us, set_status 0 us (n=3995)
virtio virtio-blk on start: ioeventfd 2 us, set_status 0 us (n=3994)
virtio virtio-net on stop: ioeventfd 5 us, set_status 1 us (n=3995)
virtio virtio-net on start: ioeventfd 7 us, set_status 1 us (n=3994)
KVM VM ioctls per checkpoint (over 3994 stops):
      29.9 us  KVM_CLEAR_DIRTY_LOG: 14.0 calls, 2.1 us each
      14.1 us  KVM_GET_DIRTY_LOG: 18.0 calls, 0.8 us each
      12.4 us  KVM_IRQ_LINE_STATUS: 7.7 calls, 1.6 us each
       4.1 us  KVM_GET_CLOCK: 2.0 calls, 2.0 us each
       2.7 us  0xc208ae62: 3.0 calls, 0.9 us each
       1.8 us  KVM_SET_CLOCK: 1.0 calls, 1.8 us each
       1.5 us  0x4070aea0: 1.0 calls, 1.5 us each
       1.5 us  0x8070ae9f: 1.0 calls, 1.5 us each
### secondary
vm_stop: pause vCPUs 121 us, notify 139 us, drain 19 us, flush 0 us
vm_start: prepare 15 us, notify 83 us, resume vCPUs 40 us
handlers on stop (mean us, top 8 of 7):
      77.8  kvmclock_vm_state_change  (n=3999)
      16.6  net_vm_change_state_handler  (n=3999)
       3.6  kvm_pit_vm_state_change  (n=3999)
       2.7  virtio_vmstate_change  (n=7998)
       0.3  virtio_blk_dma_restart_cb  (n=3999)
       0.1  cpu_update_state  (n=3999)
       0.1  ide_restart_cb  (n=7998)
handlers on start (mean us, top 8 of 605):
      51.5  kvmclock_vm_state_change  (n=4000)
       4.1  kvm_pit_vm_state_change  (n=4000)
       2.4  virtio_vmstate_change  (n=8000)
       1.2  ide_restart_cb  (n=8000)
       1.0  net_vm_change_state_handler  (n=4000)
       0.7  0x7597a10f9c11  (n=1)
       0.5  0x7597a10f92e8  (n=1)
       0.5  0x7597a10ab49e  (n=1)
virtio virtio-blk on stop: ioeventfd 0 us, set_status 0 us (n=4000)
virtio virtio-blk on start: ioeventfd 0 us, set_status 0 us (n=4000)
virtio virtio-net on stop: ioeventfd 0 us, set_status 1 us (n=4000)
virtio virtio-net on start: ioeventfd 0 us, set_status 1 us (n=4000)
memory commits (flat view rebuild): mean 148 us, n=4000
KVM VM ioctls per checkpoint (over 3999 stops):
      80.6 us  KVM_CLEAR_DIRTY_LOG: 18.0 calls, 4.5 us each
      16.0 us  KVM_GET_DIRTY_LOG: 18.0 calls, 0.9 us each
      15.3 us  KVM_IRQ_LINE_STATUS: 13.9 calls, 1.1 us each
      11.9 us  KVM_SIGNAL_MSI: 3.0 calls, 4.0 us each
       9.9 us  0x8208ae63: 6.0 calls, 1.6 us each
       6.0 us  0x4070aea0: 3.0 calls, 2.0 us each
       2.2 us  KVM_GET_CLOCK: 1.0 calls, 2.2 us each
       1.7 us  KVM_SET_CLOCK: 1.0 calls, 1.7 us each

## memtier8
### primary
checkpoints 4184: measured downtime 1762 us, stop 322 us, start 335 us
vm_stop: pause vCPUs 126 us, notify 187 us, drain 7 us, flush 0 us
vm_start: prepare 13 us, notify 257 us, resume vCPUs 60 us
handlers on stop (mean us, top 8 of 7):
      91.2  kvmclock_vm_state_change  (n=4184)
      30.9  net_vm_change_state_handler  (n=4184)
      14.6  virtio_vmstate_change  (n=8368)
       3.7  kvm_pit_vm_state_change  (n=4184)
       0.4  virtio_blk_dma_restart_cb  (n=4184)
       0.1  cpu_update_state  (n=4184)
       0.1  ide_restart_cb  (n=8368)
handlers on start (mean us, top 8 of 7):
     146.3  net_vm_change_state_handler  (n=4184)
      61.1  kvmclock_vm_state_change  (n=4184)
       7.8  virtio_vmstate_change  (n=8368)
       3.9  kvm_pit_vm_state_change  (n=4184)
       2.0  ide_restart_cb  (n=8368)
       0.5  virtio_blk_dma_restart_cb  (n=4184)
       0.1  cpu_update_state  (n=4184)
virtio virtio-blk on stop: ioeventfd 17 us, set_status 0 us (n=4184)
virtio virtio-blk on start: ioeventfd 2 us, set_status 0 us (n=4184)
virtio virtio-net on stop: ioeventfd 5 us, set_status 1 us (n=4184)
virtio virtio-net on start: ioeventfd 7 us, set_status 3 us (n=4184)
KVM VM ioctls per checkpoint (over 4184 stops):
      88.6 us  KVM_CLEAR_DIRTY_LOG: 14.0 calls, 6.3 us each
      26.4 us  KVM_SIGNAL_MSI: 6.2 calls, 4.2 us each
      14.4 us  KVM_GET_DIRTY_LOG: 18.0 calls, 0.8 us each
      10.3 us  KVM_IRQ_LINE_STATUS: 6.7 calls, 1.6 us each
       4.2 us  KVM_GET_CLOCK: 2.0 calls, 2.1 us each
       2.8 us  0xc208ae62: 3.0 calls, 0.9 us each
       1.9 us  KVM_SET_CLOCK: 1.0 calls, 1.9 us each
       1.6 us  0x4070aea0: 1.0 calls, 1.6 us each
### secondary
vm_stop: pause vCPUs 127 us, notify 153 us, drain 21 us, flush 0 us
vm_start: prepare 15 us, notify 96 us, resume vCPUs 41 us
handlers on stop (mean us, top 8 of 7):
      89.2  kvmclock_vm_state_change  (n=4188)
      16.5  net_vm_change_state_handler  (n=4188)
       3.9  kvm_pit_vm_state_change  (n=4188)
       2.9  virtio_vmstate_change  (n=8376)
       0.4  virtio_blk_dma_restart_cb  (n=4188)
       0.1  cpu_update_state  (n=4188)
       0.1  ide_restart_cb  (n=8376)
handlers on start (mean us, top 8 of 775):
      55.4  kvmclock_vm_state_change  (n=4189)
       6.3  virtio_vmstate_change  (n=8378)
       4.4  kvm_pit_vm_state_change  (n=4189)
       1.4  ide_restart_cb  (n=8378)
       1.1  net_vm_change_state_handler  (n=4189)
       0.6  0x7597a10acd30  (n=1)
       0.5  0x7590f81fd  (n=47)
       0.5  0x7597a104fee3  (n=1)
virtio virtio-blk on stop: ioeventfd 0 us, set_status 0 us (n=4188)
virtio virtio-blk on start: ioeventfd 0 us, set_status 0 us (n=4189)
virtio virtio-net on stop: ioeventfd 0 us, set_status 1 us (n=4188)
virtio virtio-net on start: ioeventfd 0 us, set_status 9 us (n=4189)
memory commits (flat view rebuild): mean 153 us, n=4188
KVM VM ioctls per checkpoint (over 4188 stops):
      62.6 us  KVM_CLEAR_DIRTY_LOG: 18.0 calls, 3.5 us each
      16.6 us  KVM_GET_DIRTY_LOG: 18.0 calls, 0.9 us each
      13.8 us  KVM_IRQ_LINE_STATUS: 12.5 calls, 1.1 us each
       9.9 us  0x8208ae63: 6.0 calls, 1.6 us each
       8.3 us  KVM_SIGNAL_MSI: 2.5 calls, 3.3 us each
       6.2 us  0x4070aea0: 3.0 calls, 2.1 us each
       2.3 us  KVM_GET_CLOCK: 1.0 calls, 2.3 us each
       1.7 us  KVM_SET_CLOCK: 1.0 calls, 1.7 us each

