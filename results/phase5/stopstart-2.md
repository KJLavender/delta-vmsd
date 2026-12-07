# vm_stop / vm_start profile (5 ms checkpoints)

## idle
### primary
checkpoints 1439: measured downtime 1736 us, stop 1963 us, start 552 us
vm_stop: pause vCPUs 139 us, notify 1329 us, drain 3 us, flush 487 us
vm_start: prepare 13 us, notify 476 us, resume vCPUs 57 us
handlers on stop (mean us, top 8 of 7):
     610.1  virtio_vmstate_change  (n=2878)
      69.3  kvmclock_vm_state_change  (n=1439)
       2.4  net_vm_change_state_handler  (n=1439)
       1.8  kvm_pit_vm_state_change  (n=1439)
       0.3  virtio_blk_dma_restart_cb  (n=1439)
       0.1  cpu_update_state  (n=1439)
       0.1  ide_restart_cb  (n=2878)
handlers on start (mean us, top 8 of 7):
     183.5  virtio_vmstate_change  (n=2878)
      57.0  kvmclock_vm_state_change  (n=1439)
      19.2  net_vm_change_state_handler  (n=1439)
       2.3  kvm_pit_vm_state_change  (n=1439)
       2.2  ide_restart_cb  (n=2878)
       0.3  virtio_blk_dma_restart_cb  (n=1439)
       0.1  cpu_update_state  (n=1439)
virtio virtio-blk on stop: ioeventfd 639 us, set_status 0 us (n=1439)
virtio virtio-blk on start: ioeventfd 331 us, set_status 0 us (n=1439)
virtio virtio-net on stop: ioeventfd 574 us, set_status 1 us (n=1439)
virtio virtio-net on start: ioeventfd 30 us, set_status 1 us (n=1439)
ioeventfd stop virtio-net: KVM update 557 us, cleanup 8 us (n=1439)
memory commits (ioeventfds only): mean 257 us, n=5758
### secondary
vm_stop: pause vCPUs 119 us, notify 6409 us, drain 14 us, flush 20 us
vm_start: prepare 14 us, notify 443 us, resume vCPUs 40 us
handlers on stop (mean us, top 8 of 7):
    3148.5  virtio_vmstate_change  (n=2880)
      75.0  kvmclock_vm_state_change  (n=1440)
       2.5  net_vm_change_state_handler  (n=1440)
       1.8  kvm_pit_vm_state_change  (n=1440)
       0.3  virtio_blk_dma_restart_cb  (n=1440)
       0.1  cpu_update_state  (n=1440)
       0.0  ide_restart_cb  (n=2880)
handlers on start (mean us, top 8 of 984):
     185.4  virtio_vmstate_change  (n=2880)
      48.4  kvmclock_vm_state_change  (n=1440)
       2.5  kvm_pit_vm_state_change  (n=1440)
       1.1  ide_restart_cb  (n=2880)
       0.9  net_vm_change_state_handler  (n=1440)
       0.5  0x70bd54002  (n=39)
       0.5  0x70ba5fcf9951  (n=1)
       0.5  0x70ba5fc29ecf  (n=1)
virtio virtio-blk on stop: ioeventfd 5708 us, set_status 0 us (n=1440)
virtio virtio-blk on start: ioeventfd 341 us, set_status 0 us (n=1441)
virtio virtio-net on stop: ioeventfd 581 us, set_status 1 us (n=1440)
virtio virtio-net on start: ioeventfd 24 us, set_status 1 us (n=1441)
ioeventfd stop virtio-net: KVM update 565 us, cleanup 8 us (n=1440)
memory commits (ioeventfds only): mean 1519 us, n=5764
memory commits (flat view rebuild): mean 126 us, n=1441

## memtier8
### primary
checkpoints 1463: measured downtime 2762 us, stop 2184 us, start 806 us
vm_stop: pause vCPUs 140 us, notify 1549 us, drain 3 us, flush 485 us
vm_start: prepare 12 us, notify 731 us, resume vCPUs 57 us
handlers on stop (mean us, top 8 of 7):
     664.3  virtio_vmstate_change  (n=2926)
      93.0  kvmclock_vm_state_change  (n=1463)
      88.1  net_vm_change_state_handler  (n=1463)
       1.8  kvm_pit_vm_state_change  (n=1463)
       0.4  virtio_blk_dma_restart_cb  (n=1463)
       0.1  cpu_update_state  (n=1463)
       0.1  ide_restart_cb  (n=2926)
handlers on start (mean us, top 8 of 7):
     285.1  net_vm_change_state_handler  (n=1463)
     179.8  virtio_vmstate_change  (n=2926)
      56.1  kvmclock_vm_state_change  (n=1463)
       2.1  kvm_pit_vm_state_change  (n=1463)
       1.8  ide_restart_cb  (n=2926)
       0.3  virtio_blk_dma_restart_cb  (n=1463)
       0.1  cpu_update_state  (n=1463)
virtio virtio-blk on stop: ioeventfd 756 us, set_status 0 us (n=1463)
virtio virtio-blk on start: ioeventfd 325 us, set_status 0 us (n=1463)
virtio virtio-net on stop: ioeventfd 564 us, set_status 1 us (n=1463)
virtio virtio-net on start: ioeventfd 26 us, set_status 4 us (n=1463)
ioeventfd stop virtio-net: KVM update 547 us, cleanup 8 us (n=1463)
memory commits (ioeventfds only): mean 283 us, n=5852
### secondary
vm_stop: pause vCPUs 122 us, notify 5681 us, drain 15 us, flush 35 us
vm_start: prepare 14 us, notify 555 us, resume vCPUs 41 us
handlers on stop (mean us, top 8 of 7):
    2742.3  virtio_vmstate_change  (n=2926)
     135.4  kvmclock_vm_state_change  (n=1463)
      13.0  net_vm_change_state_handler  (n=1463)
       1.9  kvm_pit_vm_state_change  (n=1463)
       0.3  virtio_blk_dma_restart_cb  (n=1463)
       0.1  cpu_update_state  (n=1463)
       0.1  ide_restart_cb  (n=2926)
handlers on start (mean us, top 8 of 1002):
     240.4  virtio_vmstate_change  (n=2926)
      50.0  kvmclock_vm_state_change  (n=1463)
       2.6  kvm_pit_vm_state_change  (n=1463)
       1.1  ide_restart_cb  (n=2926)
       1.0  net_vm_change_state_handler  (n=1463)
       0.5  0x70ba5fcf94e5  (n=1)
       0.5  0x70ba5fd55ce2  (n=1)
       0.5  0x70ba5fda1234  (n=1)
virtio virtio-blk on stop: ioeventfd 4836 us, set_status 0 us (n=1463)
virtio virtio-blk on start: ioeventfd 425 us, set_status 0 us (n=1464)
virtio virtio-net on stop: ioeventfd 640 us, set_status 1 us (n=1463)
virtio virtio-net on start: ioeventfd 25 us, set_status 26 us (n=1464)
ioeventfd stop virtio-net: KVM update 622 us, cleanup 9 us (n=1463)
memory commits (ioeventfds only): mean 1312 us, n=5850
memory commits (flat view rebuild): mean 136 us, n=1463

