INSERT OR IGNORE INTO employees (
    first_name, last_name, email, extension, phone,
    personnal_phone, agency, whatsapp_number,
    job_title, department, photo_filename, is_active
) VALUES
(
    'Claire', 'Ndongo', 'claire.ndongo@entreprise.cm', '101',
    '+237 6 99 10 20 30', '+237 6 77 40 50 60',
    'Siège - Douala Akwa', '+237 6 99 10 20 30',
    'Directrice des Ressources Humaines', 'Ressources Humaines',
    'default-avatar.png', 1
),
(
    'Marc', 'Kamga', 'marc.kamga@entreprise.cm', '204',
    '+237 6 98 11 22 33', NULL,
    'Siège - Douala Akwa', '+237 6 98 11 22 33',
    'Responsable Infrastructure & Réseaux', 'Informatique',
    'default-avatar.png', 1
),
(
    'Amina', 'Bello', 'amina.bello@entreprise.cm', '305',
    '+237 6 91 44 55 66', '+237 6 55 77 88 99',
    'Agence Batouri', '+237 6 91 44 55 66',
    'Cheffe de Projet Commercial', 'Commercial',
    'default-avatar.png', 1
),
(
    'Jean-Paul', 'Mbarga', 'jp.mbarga@entreprise.cm', '118',
    '+237 6 94 12 34 56', NULL,
    'Agence Portiques', '+237 6 94 12 34 56',
    'Contrôleur de Gestion', 'Finance & Comptabilité',
    'default-avatar.png', 1
),
(
    'Sandrine', 'Tchouaket', 'sandrine.tchouaket@entreprise.cm', '410',
    '+237 6 96 78 90 12', '+237 6 70 11 22 33',
    'Agence Yaounde Mokolo', '+237 6 96 78 90 12',
    'Coordinatrice Logistique & Transit', 'Opérations & Logistique',
    'default-avatar.png', 1
),
(
    'David', 'Etoa', 'david.etoa@entreprise.cm', '212',
    '+237 6 93 45 67 89', NULL,
    'Agence Yaoundé Centre', '+237 6 93 45 67 89',
    'Développeur Full-Stack', 'Informatique',
    'default-avatar.png', 1
),
(
    'Nadine', 'Fokou', 'nadine.fokou@entreprise.cm', '502',
    '+237 6 95 23 45 67', NULL,
    'Agence Bafoussam A', '+237 6 95 23 45 67',
    'Responsable d''Agence Régionale', 'Commercial',
    'default-avatar.png', 1
),
(
    'Hervé', 'Essomba', 'herve.essomba@entreprise.cm', '109',
    '+237 6 90 87 65 43', '+237 6 75 99 88 77',
    'Agence Bafoussam A', '+237 6 90 87 65 43',
    'Juriste d''Entreprise', 'Direction Générale',
    'default-avatar.png', 1
);