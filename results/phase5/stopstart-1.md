# vm_stop / vm_start profile (5 ms checkpoints)

## idle
### primary
checkpoints 1426: measured downtime 1800 us, stop 2005 us, start 558 us
vm_stop: pause vCPUs 144 us, notify 1366 us, drain 2 us, flush 487 us
vm_start: prepare 13 us, notify 482 us, resume vCPUs 58 us
handlers on stop (mean us, top 8 of 7):
     624.1  virtio_vmstate_change  (n=2850)
      69.3  kvmclock_vm_state_change  (n=1425)
       2.5  net_vm_change_state_handler  (n=1425)
       1.8  kvm_pit_vm_state_change  (n=1425)
       0.3  virtio_blk_dma_restart_cb  (n=1425)
       0.1  cpu_update_state  (n=1425)
       0.0  ide_restart_cb  (n=2850)
handlers on start (mean us, top 8 of 7):
     181.9  virtio_vmstate_change  (n=2850)
      59.3  kvmclock_vm_state_change  (n=1425)
      19.5  net_vm_change_state_handler  (n=1425)
       2.5  ide_restart_cb  (n=2850)
       2.4  kvm_pit_vm_state_change  (n=1425)
       0.3  virtio_blk_dma_restart_cb  (n=1425)
       0.1  cpu_update_state  (n=1425)
### secondary
vm_stop: pause vCPUs 122 us, notify 6473 us, drain 15 us, flush 16 us
vm_start: prepare 15 us, notify 439 us, resume vCPUs 40 us
handlers on stop (mean us, top 8 of 7):
    3175.1  virtio_vmstate_change  (n=2852)
      75.1  kvmclock_vm_state_change  (n=1426)
       2.4  net_vm_change_state_handler  (n=1426)
       1.8  kvm_pit_vm_state_change  (n=1426)
       0.3  virtio_blk_dma_restart_cb  (n=1426)
       0.1  cpu_update_state  (n=1426)
       0.0  ide_restart_cb  (n=2852)
handlers on start (mean us, top 8 of 1011):
     179.2  virtio_vmstate_change  (n=2850)
      47.3  kvmclock_vm_state_change  (n=1425)
       2.6  kvm_pit_vm_state_change  (n=1425)
       1.1  net_vm_change_state_handler  (n=1425)
       1.0  ide_restart_cb  (n=2850)
       0.6  0x7949f8e6fd92  (n=1)
       0.5  0x7949f8c77f81  (n=1)
       0.5  0x7949f8e99691  (n=1)

## memtier8
### primary
checkpoints 1398: measured downtime 2800 us, stop 2082 us, start 805 us
vm_stop: pause vCPUs 139 us, notify 1484 us, drain 2 us, flush 451 us
vm_start: prepare 12 us, notify 730 us, resume vCPUs 58 us
handlers on stop (mean us, top 8 of 7):
     627.0  virtio_vmstate_change  (n=2798)
      92.9  net_vm_change_state_handler  (n=1399)
      91.2  kvmclock_vm_state_change  (n=1399)
       1.8  kvm_pit_vm_state_change  (n=1399)
       0.4  virtio_blk_dma_restart_cb  (n=1399)
       0.1  cpu_update_state  (n=1399)
       0.0  ide_restart_cb  (n=2798)
handlers on start (mean us, top 8 of 7):
     285.3  net_vm_change_state_handler  (n=1398)
     175.6  virtio_vmstate_change  (n=2796)
      58.5  kvmclock_vm_state_change  (n=1398)
       2.2  kvm_pit_vm_state_change  (n=1398)
       2.0  ide_restart_cb  (n=2796)
       0.3  virtio_blk_dma_restart_cb  (n=1398)
       0.1  cpu_update_state  (n=1398)
### secondary
vm_stop: pause vCPUs 113 us, notify 5817 us, drain 14 us, flush 39 us
vm_start: prepare 14 us, notify 499 us, resume vCPUs 41 us
handlers on stop (mean us, top 8 of 7):
    2809.8  virtio_vmstate_change  (n=2796)
     126.6  kvmclock_vm_state_change  (n=1398)
      12.3  net_vm_change_state_handler  (n=1398)
       1.9  kvm_pit_vm_state_change  (n=1398)
       0.3  virtio_blk_dma_restart_cb  (n=1398)
       0.1  cpu_update_state  (n=1398)
       0.0  ide_restart_cb  (n=2796)
handlers on start (mean us, top 8 of 975):
     206.6  virtio_vmstate_change  (n=2798)
      51.5  kvmclock_vm_state_change  (n=1399)
       2.6  kvm_pit_vm_state_change  (n=1399)
       1.1  ide_restart_cb  (n=2798)
       1.0  net_vm_change_state_handler  (n=1399)
       0.6  0x7949f8e6fd9f  (n=1)
       0.5  0x7949f8ff215c  (n=1)
       0.5  0x7949f8e99136  (n=1)

