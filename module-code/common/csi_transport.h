#pragma once

#include <stdint.h>

#define CSI_TRANSPORT_MAGIC 0x43534931
#define CSI_TRANSPORT_MAX_CSI_LEN 150

typedef struct __attribute__((packed)) {
    uint32_t magic;
    uint32_t id;
    uint32_t local_timestamp;
    float gain_compensation;
    int8_t rssi;
    int8_t noise_floor;
    int8_t fft_gain;
    uint8_t rate;
    uint8_t agc_gain;
    uint8_t channel;
    uint8_t sig_mode;
    uint8_t mcs;
    uint8_t bandwidth;
    uint8_t smoothing;
    uint8_t not_sounding;
    uint8_t aggregation;
    uint8_t stbc;
    uint8_t fec_coding;
    uint8_t sgi;
    uint8_t ampdu_cnt;
    uint8_t secondary_channel;
    uint8_t ant;
    uint8_t rx_format;
    uint8_t first_word_invalid;
    uint16_t sig_len;
    uint16_t csi_len;
    uint8_t source_mac[6];
    int8_t csi[CSI_TRANSPORT_MAX_CSI_LEN];
} csi_transport_packet_t;
