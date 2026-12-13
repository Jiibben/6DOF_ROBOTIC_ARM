// Genere par tools/table_encodeurs.py depuis : 2026-12-13_02h12, 2026-12-13_02h22, 2026-12-13_02h46, 2026-12-13_02h53. Ne pas modifier a la main.
// Correction de chaque encodeur AS5600 (millidegres), un point tous les PAS_TABLE_DEG degres a partir
// de DEBUT_TABLE_DEG : angle corrige = angle lu - table(angle lu). Vaut 0 a 0 deg (zero inchange).
#pragma once

#include <Arduino.h>

namespace principal {

static const float PAS_TABLE_DEG = 5.0f;
static const float DEBUT_TABLE_J1_DEG = -95.0f;
static const int16_t TABLE_J1[] = {1419, 1494, 1583, 1536, 1515, 1356, 1190, 924, 691, 370, 180, -85, -299, -429, -488, -471, -568, -329, -192, 0, -22, 329, 624, 603, 666, 704, 698, 612, 611, 536, 522, 434, 476, 502, 587, 679, 707, 728, 756, 779, 793};
static const float DEBUT_TABLE_J2_DEG = 0.0f;
static const int16_t TABLE_J2[] = {0};
static const float DEBUT_TABLE_J3_DEG = -120.0f;
static const int16_t TABLE_J3[] = {1527, 1530, 1647, 1671, 1740, 1694, 1639, 1551, 1365, 1198, 996, 736, 517, 329, 169, 88, 12, -43, -18, -17, -9, -21, 0, 12, 0, -40, -73, -82, -116, -84, -43, 33, 184, 283, 454, 613, 768, 917, 1031, 1128, 1173, 1236, 1227, 1157, 1016, 899, 720, 526};
static const float DEBUT_TABLE_DEG[3] = {DEBUT_TABLE_J1_DEG, DEBUT_TABLE_J2_DEG, DEBUT_TABLE_J3_DEG};
static const int16_t *const TABLES[3] = {TABLE_J1, TABLE_J2, TABLE_J3};
static const size_t TAILLE_TABLE[3] = {sizeof(TABLE_J1) / sizeof(int16_t), sizeof(TABLE_J2) / sizeof(int16_t), sizeof(TABLE_J3) / sizeof(int16_t)};

}  // namespace principal
