-- phpMyAdmin SQL Dump
-- version 5.2.3
-- https://www.phpmyadmin.net/
--
-- Host: localhost:3306
-- Generation Time: Jun 16, 2026 at 02:53 PM
-- Server version: 8.4.3
-- PHP Version: 8.3.30

SET SQL_MODE = "NO_AUTO_VALUE_ON_ZERO";
START TRANSACTION;
SET time_zone = "+07:00"; -- Waktu Indonesia Barat (WIB)

-- ========================================================
-- MEMBUAT DATABASE
-- ========================================================
CREATE DATABASE IF NOT EXISTS `db_vendor_ahp`;
USE `db_vendor_ahp`;

-- ========================================================
-- BAGIAN 1: MANAJEMEN PENGGUNA (ROLE, EMPLOYEE, USER)
-- ========================================================
CREATE TABLE `role` (
  `id_role` int UNSIGNED NOT NULL AUTO_INCREMENT,
  `role_name` varchar(255) NOT NULL,
  PRIMARY KEY (`id_role`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

INSERT INTO `role` (`id_role`, `role_name`) VALUES
(101, 'Manager Procurement'),
(102, 'Staff Procurement'),
(103, 'Customer (Divisi Lain)');

CREATE TABLE `employee` (
  `id_employee` int UNSIGNED NOT NULL AUTO_INCREMENT,
  `employee_name` varchar(255) NOT NULL,
  `phone_number` varchar(50) DEFAULT NULL,
  `address` varchar(255) DEFAULT NULL,
  `position` varchar(255) NOT NULL,
  `division` varchar(255) NOT NULL,
  PRIMARY KEY (`id_employee`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Contoh Data Dummy Pegawai
INSERT INTO `employee` (`id_employee`, `employee_name`, `position`, `division`) VALUES
(501, 'Ahmad Putra Teguh Satrya', 'Manager', 'Procurement'),
(502, 'Nayazka Faza Widjaja', 'Staff', 'Procurement'),
(503, 'Salmaa Fauziyah Koswara', 'Staff', 'IT Department'); -- Contoh Customer dari divisi IT

CREATE TABLE `user` (
  `id_user` int UNSIGNED NOT NULL AUTO_INCREMENT,
  `id_employee` int UNSIGNED NOT NULL,
  `id_role` int UNSIGNED NOT NULL,
  `username` varchar(255) NOT NULL,
  `password` varchar(255) NOT NULL,
  PRIMARY KEY (`id_user`),
  FOREIGN KEY (`id_employee`) REFERENCES `employee`(`id_employee`) ON DELETE CASCADE,
  FOREIGN KEY (`id_role`) REFERENCES `role`(`id_role`) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;


-- ========================================================
-- BAGIAN 2: DATA MASTER AHP (VENDOR & KRITERIA GLOBAL)
-- ========================================================
CREATE TABLE `vendor` (
  `id_vendor` int UNSIGNED NOT NULL AUTO_INCREMENT,
  `nama_vendor` varchar(150) NOT NULL,
  `kontak_vendor` varchar(100) DEFAULT NULL,
  PRIMARY KEY (`id_vendor`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE `kriteria` (
  `id_kriteria` int UNSIGNED NOT NULL AUTO_INCREMENT,
  `kode_kriteria` varchar(10) NOT NULL,
  `nama_kriteria` varchar(100) NOT NULL,
  PRIMARY KEY (`id_kriteria`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE `subkriteria` (
  `id_subkriteria` int UNSIGNED NOT NULL AUTO_INCREMENT,
  `id_kriteria` int UNSIGNED NOT NULL,
  `kode_subkriteria` varchar(10) NOT NULL,
  `nama_subkriteria` varchar(100) NOT NULL,
  PRIMARY KEY (`id_subkriteria`),
  FOREIGN KEY (`id_kriteria`) REFERENCES `kriteria`(`id_kriteria`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;


-- ========================================================
-- BAGIAN 3: TRANSAKSIONAL PURCHASE REQUISITION (PR)
-- ========================================================
CREATE TABLE `purchase_requisition` (
  `id_pr` int UNSIGNED NOT NULL AUTO_INCREMENT,
  `id_user_customer` int UNSIGNED NOT NULL,
  `deskripsi_kebutuhan` text NOT NULL,
  `tanggal_pr` date NOT NULL,
  `status` enum('Menunggu Penilaian','Selesai AHP','PO Diproses') DEFAULT 'Menunggu Penilaian',
  PRIMARY KEY (`id_pr`),
  FOREIGN KEY (`id_user_customer`) REFERENCES `user`(`id_user`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;


-- ========================================================
-- BAGIAN 4: PROSES AHP PER PURCHASE REQUISITION
-- ========================================================

-- Input form AHP oleh Customer saat submit PR
CREATE TABLE `perbandingan_kriteria` (
  `id_perbandingan` int UNSIGNED NOT NULL AUTO_INCREMENT,
  `id_pr` int UNSIGNED NOT NULL,
  `kriteria_1` int UNSIGNED NOT NULL,
  `kriteria_2` int UNSIGNED NOT NULL,
  `nilai_saaty` decimal(10,4) NOT NULL,
  PRIMARY KEY (`id_perbandingan`),
  FOREIGN KEY (`id_pr`) REFERENCES `purchase_requisition`(`id_pr`) ON DELETE CASCADE,
  FOREIGN KEY (`kriteria_1`) REFERENCES `kriteria`(`id_kriteria`) ON DELETE CASCADE,
  FOREIGN KEY (`kriteria_2`) REFERENCES `kriteria`(`id_kriteria`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Menyimpan hasil kalkulasi Bobot Prioritas dari input Customer di atas
CREATE TABLE `bobot_kriteria_pr` (
  `id_bobot` int UNSIGNED NOT NULL AUTO_INCREMENT,
  `id_pr` int UNSIGNED NOT NULL,
  `id_kriteria` int UNSIGNED NOT NULL,
  `bobot_prioritas` decimal(10,4) NOT NULL,
  PRIMARY KEY (`id_bobot`),
  FOREIGN KEY (`id_pr`) REFERENCES `purchase_requisition`(`id_pr`) ON DELETE CASCADE,
  FOREIGN KEY (`id_kriteria`) REFERENCES `kriteria`(`id_kriteria`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Input skor mentah vendor untuk PR terkait (Oleh Manager/Sistem)
CREATE TABLE `evaluasi_vendor` (
  `id_evaluasi` int UNSIGNED NOT NULL AUTO_INCREMENT,
  `id_pr` int UNSIGNED NOT NULL,
  `id_vendor` int UNSIGNED NOT NULL,
  `id_kriteria` int UNSIGNED NOT NULL,
  `nilai_awal` decimal(10,4) NOT NULL,
  PRIMARY KEY (`id_evaluasi`),
  FOREIGN KEY (`id_pr`) REFERENCES `purchase_requisition`(`id_pr`) ON DELETE CASCADE,
  FOREIGN KEY (`id_vendor`) REFERENCES `vendor`(`id_vendor`) ON DELETE CASCADE,
  FOREIGN KEY (`id_kriteria`) REFERENCES `kriteria`(`id_kriteria`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Hasil final rekomendasi vendor yang dilihat oleh Staff Procurement
CREATE TABLE `hasil_akhir` (
  `id_hasil` int UNSIGNED NOT NULL AUTO_INCREMENT,
  `id_pr` int UNSIGNED NOT NULL,
  `id_vendor` int UNSIGNED NOT NULL,
  `total_skor` decimal(10,4) NOT NULL,
  `ranking` int UNSIGNED DEFAULT NULL,
  PRIMARY KEY (`id_hasil`),
  FOREIGN KEY (`id_pr`) REFERENCES `purchase_requisition`(`id_pr`) ON DELETE CASCADE,
  FOREIGN KEY (`id_vendor`) REFERENCES `vendor`(`id_vendor`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

ALTER TABLE `purchase_requisition`
  ADD COLUMN `judul_pengadaan` VARCHAR(200) NOT NULL AFTER `id_user_customer`,
  ADD COLUMN `unit_pemohon` VARCHAR(100) NOT NULL AFTER `judul_pengadaan`,
  ADD COLUMN `kategori_pengadaan` VARCHAR(100) NOT NULL AFTER `unit_pemohon`,
  ADD COLUMN `jumlah_kuantitas` INT NOT NULL DEFAULT 1 AFTER `kategori_pengadaan`,
  ADD COLUMN `satuan` VARCHAR(50) NOT NULL DEFAULT 'Unit' AFTER `jumlah_kuantitas`,
  ADD COLUMN `estimasi_anggaran` DECIMAL(15,2) NOT NULL DEFAULT 0 AFTER `satuan`,
  ADD COLUMN `tanggal_dibutuhkan` DATE NULL AFTER `tanggal_pr`,
  ADD COLUMN `catatan_procurement` TEXT NULL AFTER `status`;