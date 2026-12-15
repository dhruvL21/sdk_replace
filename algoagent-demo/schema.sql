CREATE TABLE IF NOT EXISTS inventory (
 sku text PRIMARY KEY,
 name text NOT NULL,
 size text NOT NULL,
 stock integer NOT NULL CHECK(stock>=0),
 unit_cost numeric(12,2) NOT NULL CHECK(unit_cost>=0),
 created_on date NOT NULL,
 last_sale date,
 sold_30 integer NOT NULL CHECK(sold_30>=0),
 lead_days integer NOT NULL CHECK(lead_days>=0),
 safety_stock integer NOT NULL CHECK(safety_stock>=0)
);
CREATE TABLE IF NOT EXISTS agent_operations (
 operation_id text PRIMARY KEY,
 request jsonb NOT NULL,
 result jsonb NOT NULL,
 created_at timestamptz NOT NULL DEFAULT now()
);
INSERT INTO inventory VALUES
('DJ-S','Denim Jacket','S',120,1500,current_date-200,current_date-5,60,7,15),
('DJ-M','Denim Jacket','M',80,1500,current_date-200,current_date-3,45,7,15),
('DJ-L','Denim Jacket','L',35,1500,current_date-200,current_date-115,0,7,15),
('CS-M','Casual Shirt','M',60,600,current_date-180,current_date-98,0,5,10),
('WS-42','White Sneakers','42',20,1500,current_date-200,current_date-130,0,10,5),
('BT-S','Basic Tee','S',8,350,current_date-100,current_date-1,90,5,10),
('BT-M','Basic Tee','M',12,350,current_date-100,current_date-2,60,5,10),
('CH-L','Chinos','L',25,850,current_date-80,current_date-20,2,9,5)
ON CONFLICT(sku) DO NOTHING;
