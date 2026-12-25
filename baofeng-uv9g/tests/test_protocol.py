"""Tests for the Clone Protocol against the Fake Radio."""

from __future__ import annotations

from dataclasses import replace
from typing import Callable

import pytest

from uv9g.channel import Channel, decode_slot, encode_slot
from uv9g.fake_radio import FakeRadio
from uv9g.image import Image, blank_image
from uv9g.protocol import (Job, Progress, ReadResult, WriteMode, WriteResult,
                           changed_blocks, read_radio, verify_reads, write_radio)
from uv9g.result import Err, Result
from uv9g.settings import SPEC_BY_KEY, write_setting


def job_for(radio: FakeRadio, cancel_after: int = -1) -> tuple[Job, list[Progress]]:
    seen: list[Progress] = []

    def cancelled() -> bool:
        return 0 <= cancel_after <= len(seen)

    return Job(radio, seen.append, cancelled, lambda s: None), seen


def saver(store: list[Image]) -> Callable[[Image], Result[str]]:
    def save(image: Image) -> Result[str]:
        store.append(image)
        return "2026-12-25T000000-uv9g-before-write.img"
    return save


@pytest.mark.parametrize("model_b", [False, True])
@pytest.mark.parametrize("dropped", [False, True])
def test_read_gets_the_whole_memory(sample: Image, model_b: bool, dropped: bool) -> None:
    radio = FakeRadio(bytearray(sample.memory), ack_each_request=model_b, dropped_byte=dropped)
    job, seen = job_for(radio)
    result = read_radio(job)
    assert isinstance(result, ReadResult)
    assert result.image.memory == sample.memory
    assert result.image.ident == radio.ident
    assert result.dropped_byte is dropped
    assert seen[-1].done == seen[-1].total


def test_silent_radio(sample: Image) -> None:
    radio = FakeRadio(bytearray(sample.memory), silent=True)
    result = read_radio(job_for(radio)[0])
    assert isinstance(result, Err) and result.kind == "no_response"


@pytest.mark.parametrize("model_b", [False, True])
@pytest.mark.parametrize("dropped", [False, True])
def test_write_changes_only_what_was_edited(sample: Image, model_b: bool, dropped: bool) -> None:
    radio = FakeRadio(bytearray(sample.memory), ack_each_request=model_b, dropped_byte=dropped)
    mem = encode_slot(sample.memory, 5, Channel(rx_hz=146_520_000, tx_hz=146_520_000, name="CALL"))
    assert not isinstance(mem, Err)
    mem2 = write_setting(mem, SPEC_BY_KEY["squelch"], 4)
    assert not isinstance(mem2, Err)
    backups: list[Image] = []
    result = write_radio(job_for(radio)[0], replace(sample, memory=mem2), WriteMode.MERGED,
                         saver(backups), verify=True)
    assert isinstance(result, WriteResult), result
    assert result.verified and result.blocks_written == 3
    assert bytes(radio.memory) == mem2
    assert backups[0].memory == sample.memory


def test_merged_write_keeps_radio_calibration(sample: Image) -> None:
    radio = FakeRadio(bytearray(sample.memory))
    blank = blank_image()
    result = write_radio(job_for(radio)[0], blank, WriteMode.MERGED, saver([]), verify=True)
    assert isinstance(result, WriteResult)
    after = bytes(radio.memory)
    assert after[0x1F00:0x1FC0] == sample.memory[0x1F00:0x1FC0]
    assert after[0x1E80:0x1EE0] == sample.memory[0x1E80:0x1EE0]
    assert after[0x0E50:0x0E60] == sample.memory[0x0E50:0x0E60]
    assert decode_slot(after, 1) is None


def test_exact_write_refuses_other_radio(sample: Image) -> None:
    radio = FakeRadio(bytearray(sample.memory))
    result = write_radio(job_for(radio)[0], blank_image(), WriteMode.EXACT, saver([]), verify=True)
    assert isinstance(result, Err) and result.kind == "aux_mismatch"
    assert bytes(radio.memory) == sample.memory and radio.writes == []


def test_exact_write_restores_backup(sample: Image) -> None:
    changed = bytearray(sample.memory)
    changed[0x0E20] = 7
    changed[0x1EE0:0x1EE7] = b"HELLO  "
    radio = FakeRadio(changed)
    result = write_radio(job_for(radio)[0], sample, WriteMode.EXACT, saver([]), verify=True)
    assert isinstance(result, WriteResult)
    assert bytes(radio.memory) == sample.memory


def test_backup_failure_writes_nothing(sample: Image) -> None:
    radio = FakeRadio(bytearray(sample.memory))
    result = write_radio(job_for(radio)[0], blank_image(), WriteMode.MERGED,
                         lambda image: Err("write_failed", "disk full"), verify=True)
    assert isinstance(result, Err) and result.kind == "backup_failed"
    assert radio.writes == []


def test_refused_write_says_partial(sample: Image) -> None:
    radio = FakeRadio(bytearray(sample.memory), refuse_write_at=0x0010)
    result = write_radio(job_for(radio)[0], blank_image(), WriteMode.MERGED, saver([]), verify=True)
    assert isinstance(result, Err) and result.kind == "write_failed"
    assert "backup" in result.detail


def test_corrupt_write_fails_verify(sample: Image) -> None:
    radio = FakeRadio(bytearray(sample.memory), corrupt_write_at=0x0010)
    result = write_radio(job_for(radio)[0], blank_image(), WriteMode.MERGED, saver([]), verify=True)
    assert isinstance(result, Err) and result.kind == "verify_failed"


def test_cancel_during_read_writes_nothing(sample: Image) -> None:
    radio = FakeRadio(bytearray(sample.memory))
    job, _ = job_for(radio, cancel_after=20)
    result = write_radio(job, blank_image(), WriteMode.MERGED, saver([]), verify=True)
    assert isinstance(result, Err) and result.kind == "cancelled"
    assert radio.writes == []


def test_nothing_to_write(sample: Image) -> None:
    radio = FakeRadio(bytearray(sample.memory))
    result = write_radio(job_for(radio)[0], sample, WriteMode.MERGED, saver([]), verify=True)
    assert isinstance(result, WriteResult) and result.blocks_written == 0 and not result.verified


def test_block_helpers() -> None:
    old = bytes(0x2000)
    new = bytearray(old)
    new[0x15] = 1
    new[0x1FC3] = 1
    blocks = changed_blocks(old, bytes(new), ((0x0000, 0x0DF0), (0x1E80, 0x2000)))
    assert blocks == (0x0010, 0x1FC0)
    assert verify_reads(blocks) == ((0x0000, 0x40), (0x1FC0, 0x10))


def test_second_session_on_the_same_fake_radio(sample: Image) -> None:
    radio = FakeRadio(bytearray(sample.memory))
    assert isinstance(read_radio(job_for(radio)[0]), ReadResult)
    assert isinstance(read_radio(job_for(radio)[0]), ReadResult)
