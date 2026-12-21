#include <stdbool.h>
#include <stdio.h>
#include <string.h>

#include "esp_idf_version.h"
#include "esp_log.h"
#include "esp_mac.h"
#include "esp_netif.h"
#include "esp_now.h"
#include "esp_wifi.h"
#include "nvs_flash.h"
#include "rom/ets_sys.h"
#include "freertos/FreeRTOS.h"
#include "freertos/queue.h"
#include "freertos/task.h"

#include "csi_transport.h"

#if ESP_IDF_VERSION >= ESP_IDF_VERSION_VAL(6, 0, 0)
#define WIFI_BW_HT20 WIFI_BW20
#define WIFI_BW_HT40 WIFI_BW40
#define ESP_IF_WIFI_STA ESP_MAC_WIFI_STA
#endif

#define CONFIG_LESS_INTERFERENCE_CHANNEL 11
#if CONFIG_IDF_TARGET_ESP32C5 || CONFIG_IDF_TARGET_ESP32C61 || (CONFIG_IDF_TARGET_ESP32C6 && ESP_IDF_VERSION >= ESP_IDF_VERSION_VAL(5, 4, 0))
#define CONFIG_WIFI_BAND_MODE WIFI_BAND_MODE_2G_ONLY
#define CONFIG_WIFI_2G_BANDWIDTHS WIFI_BW_HT40
#define CONFIG_WIFI_5G_BANDWIDTHS WIFI_BW_HT40
#define CONFIG_WIFI_2G_PROTOCOL WIFI_PROTOCOL_11N
#define CONFIG_WIFI_5G_PROTOCOL WIFI_PROTOCOL_11N
#else
#define CONFIG_WIFI_BANDWIDTH WIFI_BW_HT40
#endif

static const char *TAG = "csi_central";

typedef struct {
    uint8_t node_mac[6];
    csi_transport_packet_t packet;
} received_frame_t;

static QueueHandle_t s_frame_queue;
typedef char csi_packet_must_fit_espnow_v1[
    sizeof(csi_transport_packet_t) <= ESP_NOW_MAX_DATA_LEN ? 1 : -1
];

static void wifi_init(void)
{
    ESP_ERROR_CHECK(esp_event_loop_create_default());
    ESP_ERROR_CHECK(esp_netif_init());
    wifi_init_config_t cfg = WIFI_INIT_CONFIG_DEFAULT();
    ESP_ERROR_CHECK(esp_wifi_init(&cfg));
    ESP_ERROR_CHECK(esp_wifi_set_mode(WIFI_MODE_STA));
    ESP_ERROR_CHECK(esp_wifi_set_storage(WIFI_STORAGE_RAM));

#if CONFIG_IDF_TARGET_ESP32C5
    ESP_ERROR_CHECK(esp_wifi_start());
    ESP_ERROR_CHECK(esp_wifi_set_band_mode(CONFIG_WIFI_BAND_MODE));
    wifi_protocols_t protocols = {
        .ghz_2g = CONFIG_WIFI_2G_PROTOCOL,
        .ghz_5g = CONFIG_WIFI_5G_PROTOCOL,
    };
    ESP_ERROR_CHECK(esp_wifi_set_protocols(ESP_IF_WIFI_STA, &protocols));
    wifi_bandwidths_t bandwidth = {
        .ghz_2g = CONFIG_WIFI_2G_BANDWIDTHS,
        .ghz_5g = CONFIG_WIFI_5G_BANDWIDTHS,
    };
    ESP_ERROR_CHECK(esp_wifi_set_bandwidths(ESP_IF_WIFI_STA, &bandwidth));
#elif (CONFIG_IDF_TARGET_ESP32C6 && ESP_IDF_VERSION >= ESP_IDF_VERSION_VAL(5, 4, 0)) || CONFIG_IDF_TARGET_ESP32C61
    ESP_ERROR_CHECK(esp_wifi_start());
    ESP_ERROR_CHECK(esp_wifi_set_band_mode(CONFIG_WIFI_BAND_MODE));
    wifi_protocols_t protocols = {
        .ghz_2g = CONFIG_WIFI_2G_PROTOCOL,
    };
    ESP_ERROR_CHECK(esp_wifi_set_protocols(ESP_IF_WIFI_STA, &protocols));
    wifi_bandwidths_t bandwidth = {
        .ghz_2g = CONFIG_WIFI_2G_BANDWIDTHS,
    };
    ESP_ERROR_CHECK(esp_wifi_set_bandwidths(ESP_IF_WIFI_STA, &bandwidth));
#else
    ESP_ERROR_CHECK(esp_wifi_set_bandwidth(ESP_IF_WIFI_STA, CONFIG_WIFI_BANDWIDTH));
    ESP_ERROR_CHECK(esp_wifi_start());
#endif

    ESP_ERROR_CHECK(esp_wifi_set_ps(WIFI_PS_NONE));
#if CONFIG_IDF_TARGET_ESP32C5
    if ((CONFIG_WIFI_BAND_MODE == WIFI_BAND_MODE_2G_ONLY && CONFIG_WIFI_2G_BANDWIDTHS == WIFI_BW_HT20)
            || (CONFIG_WIFI_BAND_MODE == WIFI_BAND_MODE_5G_ONLY && CONFIG_WIFI_5G_BANDWIDTHS == WIFI_BW_HT20)) {
        ESP_ERROR_CHECK(esp_wifi_set_channel(CONFIG_LESS_INTERFERENCE_CHANNEL, WIFI_SECOND_CHAN_NONE));
    } else {
        ESP_ERROR_CHECK(esp_wifi_set_channel(CONFIG_LESS_INTERFERENCE_CHANNEL, WIFI_SECOND_CHAN_BELOW));
    }
#elif (CONFIG_IDF_TARGET_ESP32C6 && ESP_IDF_VERSION >= ESP_IDF_VERSION_VAL(5, 4, 0)) || CONFIG_IDF_TARGET_ESP32C61
    if (CONFIG_WIFI_BAND_MODE == WIFI_BAND_MODE_2G_ONLY && CONFIG_WIFI_2G_BANDWIDTHS == WIFI_BW_HT20) {
        ESP_ERROR_CHECK(esp_wifi_set_channel(CONFIG_LESS_INTERFERENCE_CHANNEL, WIFI_SECOND_CHAN_NONE));
    } else {
        ESP_ERROR_CHECK(esp_wifi_set_channel(CONFIG_LESS_INTERFERENCE_CHANNEL, WIFI_SECOND_CHAN_BELOW));
    }
#else
    if (CONFIG_WIFI_BANDWIDTH == WIFI_BW_HT20) {
        ESP_ERROR_CHECK(esp_wifi_set_channel(CONFIG_LESS_INTERFERENCE_CHANNEL, WIFI_SECOND_CHAN_NONE));
    } else {
        ESP_ERROR_CHECK(esp_wifi_set_channel(CONFIG_LESS_INTERFERENCE_CHANNEL, WIFI_SECOND_CHAN_BELOW));
    }
#endif
}

#if ESP_IDF_VERSION >= ESP_IDF_VERSION_VAL(5, 5, 0)
static void wifi_esp_now_recv_cb(const esp_now_recv_info_t *info, const uint8_t *data, int len)
{
    if (!info || !info->src_addr) {
        return;
    }
    const uint8_t *node_mac = info->src_addr;
#else
static void wifi_esp_now_recv_cb(const uint8_t *node_mac, const uint8_t *data, int len)
{
#endif
    if (!node_mac || !data || len != sizeof(csi_transport_packet_t)) {
        return;
    }

    received_frame_t frame;
    memcpy(frame.node_mac, node_mac, sizeof(frame.node_mac));
    memcpy(&frame.packet, data, sizeof(frame.packet));
    if (frame.packet.magic != CSI_TRANSPORT_MAGIC
            || frame.packet.csi_len == 0
            || frame.packet.csi_len > CSI_TRANSPORT_MAX_CSI_LEN
            || (frame.packet.csi_len & 1)) {
        return;
    }

    if (xQueueSend(s_frame_queue, &frame, 0) != pdTRUE) {
        static uint32_t dropped_frames;
        if (++dropped_frames % 100 == 1) {
            ESP_LOGW(TAG, "Serial queue full; dropped %lu frames", (unsigned long)dropped_frames);
        }
    }
}

static void print_csv_header(void)
{
#if CONFIG_IDF_TARGET_ESP32C5 || CONFIG_IDF_TARGET_ESP32C6 || CONFIG_IDF_TARGET_ESP32C61
    ets_printf("type,node_mac,id,mac,rssi,rate,noise_floor,fft_gain,agc_gain,channel,local_timestamp,sig_len,rx_state,len,first_word,data\n");
#else
    ets_printf("type,node_mac,id,mac,rssi,rate,sig_mode,mcs,bandwidth,smoothing,not_sounding,aggregation,stbc,fec_coding,sgi,noise_floor,ampdu_cnt,channel,secondary_channel,local_timestamp,ant,sig_len,rx_format,len,first_word,data\n");
#endif
}

static void print_frame(const received_frame_t *frame)
{
    const csi_transport_packet_t *packet = &frame->packet;
#if CONFIG_IDF_TARGET_ESP32C5 || CONFIG_IDF_TARGET_ESP32C6 || CONFIG_IDF_TARGET_ESP32C61
    ets_printf("CSI_DATA," MACSTR ",%lu," MACSTR ",%d,%d,%d,%d,%d,%d,%lu,%d,%d,%d,%d,\"[",
               MAC2STR(frame->node_mac), (unsigned long)packet->id,
               MAC2STR(packet->source_mac), packet->rssi, packet->rate,
               packet->noise_floor, packet->fft_gain, packet->agc_gain,
               packet->channel, (unsigned long)packet->local_timestamp,
               packet->sig_len, packet->rx_format, packet->csi_len,
               packet->first_word_invalid);
#else
    ets_printf("CSI_DATA," MACSTR ",%lu," MACSTR ",%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%lu,%d,%d,%d,%d,%d,\"[",
               MAC2STR(frame->node_mac), (unsigned long)packet->id,
               MAC2STR(packet->source_mac), packet->rssi, packet->rate,
               packet->sig_mode, packet->mcs, packet->bandwidth,
               packet->smoothing, packet->not_sounding, packet->aggregation,
               packet->stbc, packet->fec_coding, packet->sgi,
               packet->noise_floor, packet->ampdu_cnt, packet->channel,
               packet->secondary_channel, (unsigned long)packet->local_timestamp,
               packet->ant, packet->sig_len, packet->rx_format,
               packet->csi_len, packet->first_word_invalid);
#endif

    for (uint16_t i = 0; i < packet->csi_len; ++i) {
        if (i > 0) {
            ets_printf(",");
        }
        ets_printf("%d", (int16_t)(packet->gain_compensation * packet->csi[i]));
    }
    ets_printf("]\"\n");
}

static void serial_output_task(void *arg)
{
    (void)arg;
    received_frame_t frame;
    while (true) {
        if (xQueueReceive(s_frame_queue, &frame, portMAX_DELAY) == pdTRUE) {
            print_frame(&frame);
        }
    }
}

void app_main(void)
{
    esp_err_t ret = nvs_flash_init();
    if (ret == ESP_ERR_NVS_NO_FREE_PAGES || ret == ESP_ERR_NVS_NEW_VERSION_FOUND) {
        ESP_ERROR_CHECK(nvs_flash_erase());
        ret = nvs_flash_init();
    }
    ESP_ERROR_CHECK(ret);

    s_frame_queue = xQueueCreate(32, sizeof(received_frame_t));
    ESP_ERROR_CHECK(s_frame_queue ? ESP_OK : ESP_ERR_NO_MEM);
    ESP_ERROR_CHECK(xTaskCreate(serial_output_task, "csi_serial", 6144, NULL, 5, NULL) == pdPASS
                    ? ESP_OK : ESP_ERR_NO_MEM);

    wifi_init();
    ESP_ERROR_CHECK(esp_now_init());
    ESP_ERROR_CHECK(esp_now_register_recv_cb(wifi_esp_now_recv_cb));

    print_csv_header();
    ESP_LOGI(TAG, "Listening for CSI receiver nodes on channel %d", CONFIG_LESS_INTERFERENCE_CHANNEL);
}
