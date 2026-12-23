-- Every person and number below is invented.
INSERT INTO employees VALUES
('E101','Ananya Rao','Engineering Manager','Engineering','Bengaluru','2019-06-03',NULL,'employee','ananya.rao@acme.example','+91 98450 11201','AKZPR4821M','50100234567101'),
('E102','Rahul Mehta','Software Engineer','Engineering','Bengaluru','2022-08-16','E101','employee','rahul.mehta@acme.example','+91 98110 22302','BXQPM7315K','50100234567102'),
('E103','Sara Khan','Product Designer','Design','Delhi','2024-01-08','E101','employee','sara.khan@acme.example','+91 99100 33403','CFTPK9042L','50100234567103'),
('E104','Vikram Iyer','HR Business Partner','People','Delhi','2020-02-17',NULL,'hr','vikram.iyer@acme.example','+91 98180 44504','DHJPI5567N','50100234567104'),
('E105','Neha Gupta','IT Support Engineer','IT','Bengaluru','2021-11-22',NULL,'it','neha.gupta@acme.example','+91 97390 55605','EMRPG2286Q','50100234567105');

INSERT INTO leave_balances VALUES
('E101','earned',18,12),('E101','casual',8,5),('E101','sick',10,1),
('E102','earned',18,10),('E102','casual',8,6),('E102','sick',10,3),
('E103','earned',18,15.5),('E103','casual',8,8),('E103','sick',10,4),
('E104','earned',18,7),('E104','casual',8,2),('E104','sick',10,0),
('E105','earned',18,10),('E105','casual',8,3),('E105','sick',10,6);

INSERT INTO leave_requests (employee_id, leave_type, starts_on, ends_on, status) VALUES
('E102','earned','2026-12-28','2026-12-31','approved'),
('E102','casual','2027-01-15','2027-01-15','pending'),
('E103','earned','2026-12-24','2026-12-24','rejected');

INSERT INTO assets VALUES
('LT-2201','E101','laptop','ThinkPad X1 Carbon Gen 12','2024-07-10'),
('LT-1874','E102','laptop','Dell Latitude 7440','2022-08-16'),
('MN-0310','E102','monitor','LG 27UP850','2023-03-02'),
('LT-2050','E103','laptop','MacBook Pro 14 M3','2024-01-08'),
('LT-1990','E104','laptop','Dell Latitude 7430','2023-05-20'),
('LT-2107','E105','laptop','ThinkPad T14 Gen 4','2023-11-14');

INSERT INTO tickets (requester_id, category, priority, summary, status) VALUES
('E102','IT','medium','External monitor flickers when connected over USB-C','open');
