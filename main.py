from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Optional, Dict, Any
import re
import sqlite3
from datetime import datetime
import os
import random
import json

app = FastAPI(
    title="Credit Card Validator & Generator API",
    description="Complete CC validation and generation system - Unlimited & No restrictions",
    version="6.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

def init_db():
    conn = sqlite3.connect('card_validations.db')
    cursor = conn.cursor()
    
    # Buat table validations
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS validations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
            input_format TEXT,
            card_number TEXT,
            cleaned_number TEXT,
            card_type TEXT,
            is_valid BOOLEAN,
            luhn_total INTEGER,
            fraud_risk TEXT,
            expiration_month TEXT,
            expiration_year TEXT,
            cvv TEXT,
            length INTEGER,
            source TEXT DEFAULT 'validation'
        )
    ''')
    
    # Buat table generated_cards
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS generated_cards (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
            card_type TEXT,
            card_number TEXT,
            formatted_number TEXT,
            expiration_month TEXT,
            expiration_year TEXT,
            cvv TEXT,
            format_type TEXT,
            length INTEGER,
            is_valid BOOLEAN,
            luhn_total INTEGER,
            generated_for TEXT DEFAULT 'user'
        )
    ''')
    
    # Create indexes
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_timestamp ON validations(timestamp)')
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_type ON validations(card_type)')
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_valid ON validations(is_valid)')
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_gen_timestamp ON generated_cards(timestamp)')
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_gen_type ON generated_cards(card_type)')
    
    conn.commit()
    conn.close()

init_db()

# ==================== MODELS ====================
class ValidationRequest(BaseModel):
    card_input: str
    check_fraud: bool = True

class ValidationResponse(BaseModel):
    original_input: str
    card_number: str
    cleaned_number: str
    card_type: str
    is_valid: bool
    luhn_total: int
    luhn_remainder: int
    fraud_risk: str
    warnings: List[str]
    suggestions: List[str]
    formatted_card: str
    expiration_month: Optional[str] = None
    expiration_year: Optional[str] = None
    cvv: Optional[str] = None
    length: int

class GenerateRequest(BaseModel):
    card_type: Optional[str] = None
    count: int = 1
    include_expiry: bool = True
    include_cvv: bool = True
    format_type: str = "pipe"  # pipe, slash, dash, plain
    validate_after_generate: bool = True

class BulkGenerateRequest(BaseModel):
    counts_by_type: Dict[str, int] = {
        "Visa": 3,
        "MasterCard": 3,
        "American Express": 2,
        "Discover": 1,
        "JCB": 1
    }
    include_expiry: bool = True
    include_cvv: bool = True
    format_type: str = "pipe"

# ==================== CC GENERATOR CLASS ====================
class CCGenerator:
    """Credit Card Generator dengan berbagai tipe kartu"""
    
    def __init__(self):
        self.card_types = {
            'Visa': {
                'prefixes': ['4'],
                'lengths': [13, 16, 19],
                'cvv_length': 3,
                'formats': ['4xxx-xxxx-xxxx-xxxx', '4xxx-xxxx-xxxx-xxxx-xxx']
            },
            'MasterCard': {
                'prefixes': ['51', '52', '53', '54', '55'],
                'lengths': [16],
                'cvv_length': 3,
                'formats': ['5xxx-xxxx-xxxx-xxxx']
            },
            'American Express': {
                'prefixes': ['34', '37'],
                'lengths': [15],
                'cvv_length': 4,
                'formats': ['3xxx-xxxxxx-xxxxx']
            },
            'Discover': {
                'prefixes': ['6011', '65'],
                'lengths': [16, 19],
                'cvv_length': 3,
                'formats': ['6xxx-xxxx-xxxx-xxxx']
            },
            'JCB': {
                'prefixes': ['35'],
                'lengths': [16, 19],
                'cvv_length': 3,
                'formats': ['35xx-xxxx-xxxx-xxxx']
            },
            'Diners Club': {
                'prefixes': ['300', '301', '302', '303', '304', '305', '36', '38'],
                'lengths': [14, 16, 19],
                'cvv_length': 3,
                'formats': ['3xxx-xxxxxx-xxxx']
            },
            'Maestro': {
                'prefixes': ['5018', '5020', '5038', '5893', '6304', '6759', '6761', '6762', '6763'],
                'lengths': [12, 13, 14, 15, 16, 17, 18, 19],
                'cvv_length': 3,
                'formats': ['5xxx-xxxx-xxxx-xxxx']
            },
            'UnionPay': {
                'prefixes': ['62'],
                'lengths': [16, 17, 18, 19],
                'cvv_length': 3,
                'formats': ['62xx-xxxx-xxxx-xxxx']
            }
        }
        
    def luhn_checksum(self, card_number: str) -> int:
        """Calculate Luhn checksum digit"""
        def digits_of(n):
            return [int(d) for d in str(n)]
        
        digits = digits_of(card_number)
        odd_digits = digits[-1::-2]
        even_digits = digits[-2::-2]
        checksum = sum(odd_digits)
        
        for d in even_digits:
            checksum += sum(digits_of(d * 2))
        
        return (checksum * 9) % 10
    
    def generate_card_number(self, card_type: str, length: Optional[int] = None) -> str:
        """Generate valid card number dengan Luhn check"""
        if card_type not in self.card_types:
            card_type = 'Visa'
        
        prefixes = self.card_types[card_type]['prefixes']
        possible_lengths = self.card_types[card_type]['lengths']
        
        # Pilih panjang
        if length and length in possible_lengths:
            card_length = length
        else:
            card_length = random.choice(possible_lengths)
        
        # Pilih prefix
        prefix = random.choice(prefixes)
        
        # Generate middle digits
        middle_length = card_length - len(prefix) - 1
        middle = ''.join([str(random.randint(0, 9)) for _ in range(middle_length)])
        
        # Gabungkan prefix + middle
        base_number = prefix + middle
        
        # Hitung checksum Luhn
        checksum = self.luhn_checksum(base_number)
        
        # Gabungkan untuk mendapatkan nomor kartu valid
        card_number = base_number + str(checksum)
        
        return card_number
    
    def generate_expiry_date(self, min_year_offset: int = 1, max_year_offset: int = 5) -> tuple:
        """Generate expiry date (month, year)"""
        current_year = datetime.now().year
        year = current_year + random.randint(min_year_offset, max_year_offset)
        month = random.randint(1, 12)
        
        return f"{month:02d}", str(year)
    
    def generate_cvv(self, card_type: str) -> str:
        """Generate CVV berdasarkan tipe kartu"""
        cvv_length = self.card_types.get(card_type, {}).get('cvv_length', 3)
        cvv = ''.join([str(random.randint(0, 9)) for _ in range(cvv_length)])
        return cvv
    
    def format_card_number(self, card_number: str, card_type: str) -> str:
        """Format card number sesuai tipe"""
        if card_type == 'American Express':
            if len(card_number) == 15:
                return f"{card_number[:4]} {card_number[4:10]} {card_number[10:]}"
        elif len(card_number) == 16:
            groups = [card_number[i:i+4] for i in range(0, len(card_number), 4)]
            return ' '.join(groups)
        elif len(card_number) == 13:
            return f"{card_number[:4]} {card_number[4:7]} {card_number[7:10]} {card_number[10:]}"
        elif len(card_number) == 19:
            return f"{card_number[:4]} {card_number[4:8]} {card_number[8:12]} {card_number[12:16]} {card_number[16:]}"
        
        # Default formatting
        groups = [card_number[i:i+4] for i in range(0, len(card_number), 4)]
        return ' '.join(groups)
    
    def generate_single_card(self, card_type: str = None, 
                           include_expiry: bool = True, 
                           include_cvv: bool = True,
                           format_type: str = 'pipe') -> Dict[str, Any]:
        """Generate single credit card dengan semua detail"""
        if not card_type:
            card_type = random.choice(list(self.card_types.keys()))
        
        # Generate card number
        card_number = self.generate_card_number(card_type)
        
        # Generate expiry date
        expiry_month, expiry_year = self.generate_expiry_date() if include_expiry else (None, None)
        
        # Generate CVV
        cvv = self.generate_cvv(card_type) if include_cvv else None
        
        # Format sesuai request
        formatted = card_number
        if format_type == 'pipe' and include_expiry:
            formatted = card_number
            if include_expiry:
                formatted += f"|{expiry_month}|{expiry_year}"
                if include_cvv:
                    formatted += f"|{cvv}"
        elif format_type == 'slash' and include_expiry:
            formatted = card_number
            if include_expiry:
                formatted += f"/{expiry_month}/{expiry_year}"
                if include_cvv:
                    formatted += f"/{cvv}"
        elif format_type == 'dash' and (include_expiry or include_cvv):
            formatted = self.format_card_number(card_number, card_type)
            if include_expiry:
                formatted += f" {expiry_month}/{expiry_year[-2:]}"
                if include_cvv:
                    formatted += f" CVV:{cvv}"
            elif include_cvv:
                formatted += f" CVV:{cvv}"
        
        return {
            'card_type': card_type,
            'card_number': card_number,
            'formatted_number': self.format_card_number(card_number, card_type),
            'expiry_month': expiry_month,
            'expiry_year': expiry_year,
            'cvv': cvv,
            'formatted': formatted,
            'format_type': format_type,
            'length': len(card_number),
            'is_valid': True,
            'generated_at': datetime.now().isoformat()
        }
    
    def generate_bulk_cards(self, count: int = 10, card_type: str = None,
                          include_expiry: bool = True, include_cvv: bool = True,
                          format_type: str = 'pipe') -> List[Dict[str, Any]]:
        """Generate multiple credit cards"""
        cards = []
        for _ in range(count):
            card = self.generate_single_card(
                card_type=card_type,
                include_expiry=include_expiry,
                include_cvv=include_cvv,
                format_type=format_type
            )
            cards.append(card)
        
        return cards
    
    def generate_test_cards(self, card_type: str = 'Visa', count: int = 5) -> List[Dict[str, Any]]:
        """Generate test cards yang sudah diketahui valid"""
        test_prefixes = {
            'Visa': ['4539', '4556', '4916', '4532', '4929', '4024', '4485', '4716'],
            'MasterCard': ['51', '52', '53', '54', '55'],
            'American Express': ['34', '37'],
            'Discover': ['6011', '65'],
            'JCB': ['35'],
        }
        
        cards = []
        prefixes = test_prefixes.get(card_type, ['4'])
        
        for _ in range(count):
            prefix = random.choice(prefixes)
            length = random.choice(self.card_types.get(card_type, {}).get('lengths', [16]))
            
            middle_length = length - len(prefix) - 1
            middle = ''.join([str(random.randint(0, 9)) for _ in range(middle_length)])
            
            base = prefix + middle
            checksum = self.luhn_checksum(base)
            card_number = base + str(checksum)
            
            current_year = datetime.now().year
            year = current_year + random.randint(2, 4)
            month = random.randint(1, 12)
            
            cvv_length = self.card_types.get(card_type, {}).get('cvv_length', 3)
            cvv = ''.join([str(random.randint(0, 9)) for _ in range(cvv_length)])
            
            cards.append({
                'card_type': card_type,
                'card_number': card_number,
                'formatted_number': self.format_card_number(card_number, card_type),
                'expiry_month': f"{month:02d}",
                'expiry_year': str(year),
                'cvv': cvv,
                'formatted': f"{card_number}|{month:02d}|{year}|{cvv}",
                'is_valid': True,
                'purpose': 'test'
            })
        
        return cards

# Initialize generator
cc_generator = CCGenerator()

# ==================== HELPER FUNCTIONS ====================
def parse_card_input(card_input: str) -> Dict[str, Any]:
    """Parse input tanpa batasan format"""
    result = {
        'card_number': '',
        'expiration_month': None,
        'expiration_year': None,
        'cvv': None
    }
    
    card_input = card_input.strip()
    
    if '|' in card_input:
        parts = card_input.split('|')
        if len(parts) >= 1:
            result['card_number'] = parts[0].strip()
        if len(parts) >= 2:
            result['expiration_month'] = parts[1].strip()
        if len(parts) >= 3:
            result['expiration_year'] = parts[2].strip()
        if len(parts) >= 4:
            result['cvv'] = parts[3].strip()
    elif '/' in card_input:
        parts = card_input.split('/')
        if len(parts) >= 1:
            result['card_number'] = parts[0].strip()
        if len(parts) >= 2:
            result['expiration_month'] = parts[1].strip()
        if len(parts) >= 3:
            result['expiration_year'] = parts[2].strip()
        if len(parts) >= 4:
            result['cvv'] = parts[3].strip()
    else:
        result['card_number'] = card_input
    
    return result

def clean_card_number(card_number: str) -> str:
    """Clean card number - accept any length"""
    return re.sub(r'[^\d]', '', card_number)

def luhn_check(card_number: str) -> Dict[str, Any]:
    """Luhn check untuk panjang berapapun"""
    if not card_number.isdigit():
        return {'is_valid': False, 'total': 0, 'remainder': 0}
    
    digits = [int(d) for d in card_number]
    total = 0
    
    for i, digit in enumerate(reversed(digits)):
        if i % 2 == 1:
            doubled = digit * 2
            if doubled >= 10:
                total += 1 + (doubled % 10)
            else:
                total += doubled
        else:
            total += digit
    
    return {
        'is_valid': total % 10 == 0,
        'total': total,
        'remainder': total % 10
    }

def identify_card_type(card_number: str) -> Dict[str, Any]:
    """Identify card type - relaxed rules"""
    CARD_TYPES = {
        'Visa': {'prefixes': ['4'], 'lengths': [13, 16, 19]},
        'MasterCard': {'prefixes': ['51', '52', '53', '54', '55', '2221-2720'], 'lengths': [16]},
        'American Express': {'prefixes': ['34', '37'], 'lengths': [15]},
        'Discover': {'prefixes': ['6011', '65'], 'lengths': [16, 19]},
        'JCB': {'prefixes': ['3528-3589'], 'lengths': [16, 19]},
        'Diners Club': {'prefixes': ['300-305', '36', '38'], 'lengths': [14, 16, 19]},
        'Maestro': {'prefixes': ['5018', '5020', '5038', '5893', '6304', '6759', '6761', '6762', '6763'], 'lengths': [12, 19]},
        'UnionPay': {'prefixes': ['62'], 'lengths': [16, 17, 18, 19]},
        'Unknown': {'prefixes': [], 'lengths': []}
    }
    
    for card_type, info in CARD_TYPES.items():
        if card_type == 'Unknown':
            continue
            
        for prefix in info['prefixes']:
            if '-' in prefix:
                start, end = map(int, prefix.split('-'))
                prefix_len = len(str(start))
                if len(card_number) >= prefix_len:
                    try:
                        card_prefix = int(card_number[:prefix_len])
                        if start <= card_prefix <= end:
                            return {'type': card_type, 'length_valid': True}
                    except:
                        pass
            elif card_number.startswith(prefix):
                return {'type': card_type, 'length_valid': True}
    
    return {'type': 'Unknown', 'length_valid': True}

def mask_card(card_input: str) -> str:
    """Mask card number for display"""
    if not card_input:
        return ""
    
    numbers = re.findall(r'\d+', card_input)
    if numbers:
        full_number = ''.join(numbers)
        if len(full_number) >= 8:
            return f"{full_number[:4]}******{full_number[-4:]}"
        elif len(full_number) >= 4:
            return f"{full_number[:4]}****"
    return card_input[:10] + "..." if len(card_input) > 10 else card_input

def save_generated_card(card_data: Dict[str, Any]):
    """Save generated card to database"""
    conn = sqlite3.connect('card_validations.db')
    cursor = conn.cursor()
    
    cursor.execute('''
        INSERT INTO generated_cards 
        (card_type, card_number, formatted_number, expiration_month, 
         expiration_year, cvv, format_type, length, is_valid, luhn_total)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    ''', (
        card_data['card_type'],
        card_data['card_number'],
        card_data['formatted_number'],
        card_data.get('expiry_month'),
        card_data.get('expiry_year'),
        card_data.get('cvv'),
        card_data.get('format_type', 'pipe'),
        card_data.get('length', len(card_data['card_number'])),
        True,
        luhn_check(card_data['card_number'])['total']
    ))
    
    conn.commit()
    conn.close()

# ==================== VALIDATION ENDPOINTS ====================
@app.post("/validate", response_model=ValidationResponse)
async def validate_card(request: ValidationRequest):
    """Validate card with NO restrictions"""
    
    parsed_input = parse_card_input(request.card_input)
    card_number_raw = parsed_input['card_number']
    
    if not card_number_raw:
        raise HTTPException(status_code=400, detail="No input provided")
    
    cleaned_number = clean_card_number(card_number_raw)
    
    if not cleaned_number:
        raise HTTPException(status_code=400, detail="No digits found")
    
    if len(cleaned_number) < 4:
        raise HTTPException(status_code=400, detail="Too short for validation")
    
    luhn_result = luhn_check(cleaned_number)
    card_info = identify_card_type(cleaned_number)
    
    fraud_risk = "Low"
    warnings = []
    
    if len(set(cleaned_number)) == 1:
        warnings.append("All digits are identical")
        fraud_risk = "High"
    
    if cleaned_number.startswith('0'):
        warnings.append("Starts with zero")
    
    # Format for display
    if len(cleaned_number) <= 4:
        formatted_card = cleaned_number
    elif len(cleaned_number) == 15:
        formatted_card = f"{cleaned_number[:4]} {cleaned_number[4:10]} {cleaned_number[10:]}"
    else:
        groups = []
        for i in range(0, len(cleaned_number), 4):
            groups.append(cleaned_number[i:i+4])
        formatted_card = ' '.join(groups)
    
    suggestions = []
    if not luhn_result['is_valid']:
        suggestions.append(f"Luhn check failed. Checksum should be {(10 - luhn_result['remainder']) % 10}")
    
    if len(cleaned_number) not in [13, 15, 16, 19]:
        suggestions.append(f"Unusual length: {len(cleaned_number)} digits")
    
    # Save to DB
    conn = sqlite3.connect('card_validations.db')
    cursor = conn.cursor()
    cursor.execute('''
        INSERT INTO validations 
        (card_number, cleaned_number, card_type, is_valid, luhn_total, fraud_risk, 
         expiration_month, expiration_year, cvv, length)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    ''', (
        request.card_input,
        cleaned_number,
        card_info['type'],
        luhn_result['is_valid'],
        luhn_result['total'],
        fraud_risk,
        parsed_input['expiration_month'],
        parsed_input['expiration_year'],
        parsed_input['cvv'],
        len(cleaned_number)
    ))
    conn.commit()
    conn.close()
    
    # Mask card number
    masked_number = cleaned_number
    if len(cleaned_number) >= 8:
        masked_number = f"{cleaned_number[:4]}******{cleaned_number[-4:]}"
    
    return ValidationResponse(
        original_input=request.card_input,
        card_number=masked_number,
        cleaned_number=cleaned_number,
        card_type=card_info['type'],
        is_valid=luhn_result['is_valid'],
        luhn_total=luhn_result['total'],
        luhn_remainder=luhn_result['remainder'],
        fraud_risk=fraud_risk,
        warnings=warnings,
        suggestions=suggestions,
        formatted_card=formatted_card,
        expiration_month=parsed_input['expiration_month'],
        expiration_year=parsed_input['expiration_year'],
        cvv=parsed_input['cvv'],
        length=len(cleaned_number)
    )

@app.post("/validate/batch")
async def batch_validate(card_inputs: List[str]):
    """Batch validate unlimited cards"""
    results = []
    
    for card_input in card_inputs[:10000]:
        try:
            parsed_input = parse_card_input(card_input)
            cleaned_number = clean_card_number(parsed_input['card_number'])
            
            if not cleaned_number or len(cleaned_number) < 4:
                results.append({
                    'input': card_input,
                    'is_valid': False,
                    'error': 'Invalid input',
                    'card_type': 'Unknown',
                    'length': 0,
                    'luhn_total': 0
                })
                continue
            
            luhn_result = luhn_check(cleaned_number)
            card_info = identify_card_type(cleaned_number)
            
            fraud_risk = "Low"
            if len(set(cleaned_number)) == 1:
                fraud_risk = "High"
            
            result = {
                'input': card_input,
                'cleaned': cleaned_number,
                'card_type': card_info['type'],
                'is_valid': luhn_result['is_valid'],
                'luhn_total': luhn_result['total'],
                'length': len(cleaned_number),
                'fraud_risk': fraud_risk,
                'warnings': []
            }
            
            if cleaned_number.startswith('0'):
                result['warnings'].append("Starts with zero")
            
            results.append(result)
            
            # Save to DB
            conn = sqlite3.connect('card_validations.db')
            cursor = conn.cursor()
            cursor.execute('''
                INSERT INTO validations 
                (card_number, cleaned_number, card_type, is_valid, luhn_total, fraud_risk, length)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            ''', (
                card_input,
                cleaned_number,
                card_info['type'],
                luhn_result['is_valid'],
                luhn_result['total'],
                fraud_risk,
                len(cleaned_number)
            ))
            conn.commit()
            conn.close()
            
        except Exception as e:
            results.append({
                'input': card_input,
                'is_valid': False,
                'error': str(e)
            })
    
    return {
        'total_processed': len(results),
        'valid_count': sum(1 for r in results if r.get('is_valid', False)),
        'invalid_count': sum(1 for r in results if not r.get('is_valid', True)),
        'results': results
    }

# ==================== GENERATOR ENDPOINTS ====================
@app.post("/generate/single")
async def generate_single_card(request: GenerateRequest):
    """Generate single credit card"""
    try:
        card = cc_generator.generate_single_card(
            card_type=request.card_type,
            include_expiry=request.include_expiry,
            include_cvv=request.include_cvv,
            format_type=request.format_type
        )
        
        # Save to generated cards database
        save_generated_card(card)
        
        # Validasi otomatis jika diminta
        validation_result = None
        if request.validate_after_generate:
            try:
                validation_result = await validate_card(ValidationRequest(
                    card_input=card['formatted'],
                    check_fraud=True
                ))
                card['validation_result'] = validation_result.dict()
            except Exception as e:
                card['validation_error'] = str(e)
        
        return {
            "success": True,
            "card": card,
            "generated_at": datetime.now().isoformat()
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Generation failed: {str(e)}")

@app.post("/generate/bulk")
async def generate_bulk_cards(request: GenerateRequest):
    """Generate multiple cards of same type"""
    try:
        cards = cc_generator.generate_bulk_cards(
            count=request.count,
            card_type=request.card_type,
            include_expiry=request.include_expiry,
            include_cvv=request.include_cvv,
            format_type=request.format_type
        )
        
        # Save all cards to database
        for card in cards:
            save_generated_card(card)
        
        # Validasi batch jika diminta
        if request.validate_after_generate:
            validation_results = []
            for card in cards:
                try:
                    validation = await validate_card(ValidationRequest(
                        card_input=card['formatted'],
                        check_fraud=True
                    ))
                    validation_results.append(validation.dict())
                except Exception as e:
                    validation_results.append({"error": str(e)})
            
            for i, card in enumerate(cards):
                card['validation_result'] = validation_results[i] if i < len(validation_results) else {}
        
        return {
            "success": True,
            "count": len(cards),
            "cards": cards,
            "generated_at": datetime.now().isoformat()
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Bulk generation failed: {str(e)}")

@app.post("/generate/mixed")
async def generate_mixed_cards(request: BulkGenerateRequest):
    """Generate mixed cards by type distribution"""
    try:
        all_cards = []
        
        for card_type, count in request.counts_by_type.items():
            if count > 0:
                cards = cc_generator.generate_bulk_cards(
                    count=count,
                    card_type=card_type,
                    include_expiry=request.include_expiry,
                    include_cvv=request.include_cvv,
                    format_type=request.format_type
                )
                all_cards.extend(cards)
        
        # Shuffle cards
        random.shuffle(all_cards)
        
        # Save all cards to database
        for card in all_cards:
            save_generated_card(card)
        
        return {
            "success": True,
            "total_count": len(all_cards),
            "distribution": request.counts_by_type,
            "cards": all_cards,
            "generated_at": datetime.now().isoformat()
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Mixed generation failed: {str(e)}")

@app.get("/generate/test-cards")
async def get_test_cards(card_type: str = "Visa", count: int = 5):
    """Get pre-defined test cards"""
    try:
        cards = cc_generator.generate_test_cards(card_type=card_type, count=count)
        
        # Save test cards to database
        for card in cards:
            save_generated_card(card)
        
        return {
            "success": True,
            "card_type": card_type,
            "count": len(cards),
            "cards": cards,
            "note": "These are valid test cards with correct Luhn checksum",
            "generated_at": datetime.now().isoformat()
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Test cards generation failed: {str(e)}")

@app.get("/generate/types")
async def get_card_types():
    """Get available card types for generation"""
    types_info = {}
    
    for card_type, info in cc_generator.card_types.items():
        types_info[card_type] = {
            "prefixes": info['prefixes'],
            "lengths": info['lengths'],
            "cvv_length": info['cvv_length'],
            "example_format": info['formats'][0] if info['formats'] else "XXXX-XXXX-XXXX-XXXX"
        }
    
    return {
        "available_types": list(cc_generator.card_types.keys()),
        "types_info": types_info,
        "total_types": len(cc_generator.card_types)
    }

@app.get("/generate/format-examples")
async def get_format_examples():
    """Get examples of different output formats"""
    card = cc_generator.generate_single_card(card_type="MasterCard")
    
    examples = {
        "pipe": f"{card['card_number']}|{card['expiry_month']}|{card['expiry_year']}|{card['cvv']}",
        "slash": f"{card['card_number']}/{card['expiry_month']}/{card['expiry_year']}/{card['cvv']}",
        "dash": f"{card['formatted_number']} {card['expiry_month']}/{card['expiry_year'][-2:]} CVV:{card['cvv']}",
        "plain": card['card_number'],
        "json": json.dumps({
            "card_number": card['card_number'],
            "expiry": f"{card['expiry_month']}/{card['expiry_year']}",
            "cvv": card['cvv']
        }, indent=2)
    }
    
    return {
        "formats": {
            "pipe": "5518277840623423|08|2027|693 (Recommended for batch)",
            "slash": "5518277840623423/08/2027/693",
            "dash": "5518 2778 4062 3423 08/27 CVV:693",
            "plain": "5518277840623423 (card number only)",
            "json": "Full JSON object"
        },
        "examples": examples
    }

@app.get("/generate/stats")
async def get_generation_stats():
    """Get statistics about generated cards"""
    conn = sqlite3.connect('card_validations.db')
    cursor = conn.cursor()
    
    cursor.execute('SELECT COUNT(*) FROM generated_cards')
    total_generated = cursor.fetchone()[0]
    
    cursor.execute('''
        SELECT card_type, COUNT(*) as count 
        FROM generated_cards 
        GROUP BY card_type 
        ORDER BY count DESC
    ''')
    by_type = {row[0]: row[1] for row in cursor.fetchall()}
    
    cursor.execute('''
        SELECT strftime('%Y-%m-%d', timestamp) as date, COUNT(*) as count 
        FROM generated_cards 
        GROUP BY date 
        ORDER BY date DESC 
        LIMIT 7
    ''')
    last_7_days = [{'date': row[0], 'count': row[1]} for row in cursor.fetchall()]
    
    cursor.execute('''
        SELECT format_type, COUNT(*) as count 
        FROM generated_cards 
        GROUP BY format_type 
        ORDER BY count DESC
    ''')
    by_format = {row[0]: row[1] for row in cursor.fetchall()}
    
    conn.close()
    
    return {
        "total_generated": total_generated,
        "by_card_type": by_type,
        "last_7_days": last_7_days,
        "by_format_type": by_format,
        "last_updated": datetime.now().isoformat()
    }

# ==================== DATABASE & STATS ENDPOINTS ====================
@app.get("/stats")
async def get_stats():
    """Get unlimited stats"""
    conn = sqlite3.connect('card_validations.db')
    cursor = conn.cursor()
    
    cursor.execute('SELECT COUNT(*) FROM validations')
    total = cursor.fetchone()[0]
    
    cursor.execute('SELECT COUNT(*) FROM validations WHERE is_valid = 1')
    valid = cursor.fetchone()[0]
    
    cursor.execute('SELECT COUNT(*) FROM generated_cards')
    generated = cursor.fetchone()[0]
    
    cursor.execute('''
        SELECT card_type, COUNT(*) as count 
        FROM validations 
        GROUP BY card_type 
        ORDER BY count DESC
        LIMIT 10
    ''')
    by_type = {row[0]: row[1] for row in cursor.fetchall()}
    
    cursor.execute('''
        SELECT fraud_risk, COUNT(*) as count 
        FROM validations 
        GROUP BY fraud_risk 
        ORDER BY count DESC
    ''')
    by_fraud = {row[0]: row[1] for row in cursor.fetchall()}
    
    cursor.execute('''
        SELECT AVG(length) FROM validations WHERE length > 0
    ''')
    avg_length = cursor.fetchone()[0]
    
    conn.close()
    
    return {
        'total_validations': total,
        'valid_cards': valid,
        'invalid_cards': total - valid,
        'generated_cards': generated,
        'validity_rate': round((valid / total * 100), 2) if total > 0 else 0,
        'top_card_types': by_type,
        'fraud_distribution': by_fraud,
        'average_length': round(avg_length, 2) if avg_length else 0,
        'last_updated': datetime.now().isoformat()
    }

@app.get("/stats/detailed")
async def get_detailed_stats():
    """Get detailed statistics"""
    conn = sqlite3.connect('card_validations.db')
    cursor = conn.cursor()
    
    cursor.execute('SELECT COUNT(*) FROM validations')
    total = cursor.fetchone()[0]
    
    cursor.execute('SELECT COUNT(*) FROM validations WHERE is_valid = 1')
    valid = cursor.fetchone()[0]
    
    cursor.execute('SELECT COUNT(*) FROM validations WHERE is_valid = 0')
    invalid = cursor.fetchone()[0]
    
    cursor.execute('SELECT COUNT(*) FROM generated_cards')
    generated = cursor.fetchone()[0]
    
    cursor.execute('''
        SELECT card_type, COUNT(*) as count 
        FROM validations 
        GROUP BY card_type 
        ORDER BY count DESC
    ''')
    by_type = [{'type': row[0], 'count': row[1]} for row in cursor.fetchall()]
    
    cursor.execute('''
        SELECT fraud_risk, COUNT(*) as count 
        FROM validations 
        GROUP BY fraud_risk 
        ORDER BY count DESC
    ''')
    by_fraud_risk = [{'risk': row[0], 'count': row[1]} for row in cursor.fetchall()]
    
    cursor.execute('''
        SELECT DATE(timestamp) as date, COUNT(*) as count 
        FROM validations 
        GROUP BY DATE(timestamp) 
        ORDER BY date DESC 
        LIMIT 30
    ''')
    daily_counts = [{'date': row[0], 'count': row[1]} for row in cursor.fetchall()]
    
    cursor.execute('''
        SELECT cleaned_number, COUNT(*) as duplicates 
        FROM validations 
        GROUP BY cleaned_number 
        HAVING COUNT(*) > 1 
        ORDER BY duplicates DESC 
        LIMIT 20
    ''')
    duplicates = [{'number': mask_card(row[0]), 'count': row[1]} for row in cursor.fetchall()]
    
    cursor.execute('''
        SELECT length, COUNT(*) as count 
        FROM validations 
        WHERE length > 0 
        GROUP BY length 
        ORDER BY count DESC
        LIMIT 10
    ''')
    common_lengths = [{'length': row[0], 'count': row[1]} for row in cursor.fetchall()]
    
    cursor.execute('''
        SELECT strftime('%H', timestamp) as hour, COUNT(*) as count 
        FROM validations 
        GROUP BY hour 
        ORDER BY hour
    ''')
    hourly_activity = [{'hour': row[0], 'count': row[1]} for row in cursor.fetchall()]
    
    conn.close()
    
    return {
        'summary': {
            'total': total,
            'valid': valid,
            'invalid': invalid,
            'generated': generated,
            'validity_rate': round((valid / total * 100), 2) if total > 0 else 0,
            'invalidity_rate': round((invalid / total * 100), 2) if total > 0 else 0
        },
        'by_card_type': by_type,
        'by_fraud_risk': by_fraud_risk,
        'daily_counts': daily_counts,
        'hourly_activity': hourly_activity,
        'duplicate_cards': duplicates,
        'common_lengths': common_lengths,
        'last_updated': datetime.now().isoformat()
    }

@app.get("/all")
async def get_all_validations():
    """Get ALL validations from database"""
    conn = sqlite3.connect('card_validations.db')
    cursor = conn.cursor()
    
    cursor.execute('''
        SELECT id, timestamp, card_number, cleaned_number, card_type, 
               is_valid, luhn_total, fraud_risk, expiration_month, 
               expiration_year, cvv, length
        FROM validations 
        ORDER BY timestamp DESC
    ''')
    
    columns = [description[0] for description in cursor.description]
    all_data = []
    
    for row in cursor.fetchall():
        item = dict(zip(columns, row))
        item['card_masked'] = mask_card(item['card_number'])
        if item['cvv']:
            item['cvv_masked'] = '***'
        if item['expiration_year']:
            item['expiration_year_short'] = str(item['expiration_year'])[-2:]
        all_data.append(item)
    
    cursor.execute('''
        SELECT id, timestamp, card_type, card_number, formatted_number,
               expiration_month, expiration_year, cvv, format_type, length
        FROM generated_cards 
        ORDER BY timestamp DESC
        LIMIT 1000
    ''')
    
    generated_columns = [description[0] for description in cursor.description]
    generated_data = []
    
    for row in cursor.fetchall():
        item = dict(zip(generated_columns, row))
        item['card_masked'] = mask_card(item['card_number'])
        if item['cvv']:
            item['cvv_masked'] = '***'
        if item['expiration_year']:
            item['expiration_year_short'] = str(item['expiration_year'])[-2:]
        item['source'] = 'generated'
        generated_data.append(item)
    
    conn.close()
    
    return {
        'total_validations': len(all_data),
        'total_generated': len(generated_data),
        'validations': all_data,
        'generated_cards': generated_data,
        'last_updated': datetime.now().isoformat()
    }

@app.get("/recent")
async def get_recent(limit: int = 10000):
    """Get recent validations - parameter limit"""
    conn = sqlite3.connect('card_validations.db')
    cursor = conn.cursor()
    
    if limit <= 0:
        cursor.execute('''
            SELECT id, timestamp, card_number, card_type, is_valid, luhn_total, fraud_risk, length 
            FROM validations 
            ORDER BY timestamp DESC
        ''')
    else:
        cursor.execute('''
            SELECT id, timestamp, card_number, card_type, is_valid, luhn_total, fraud_risk, length 
            FROM validations 
            ORDER BY timestamp DESC 
            LIMIT ?
        ''', (limit,))
    
    recent = [
        {
            'id': row[0],
            'timestamp': row[1],
            'card_masked': mask_card(row[2]),
            'card_type': row[3],
            'is_valid': bool(row[4]),
            'luhn_total': row[5],
            'fraud_risk': row[6],
            'length': row[7]
        }
        for row in cursor.fetchall()
    ]
    
    conn.close()
    return {
        'total': len(recent),
        'recent_validations': recent,
        'showing_all': limit <= 0
    }

@app.get("/generated/recent")
async def get_recent_generated(limit: int = 100):
    """Get recently generated cards"""
    conn = sqlite3.connect('card_validations.db')
    cursor = conn.cursor()
    
    cursor.execute('''
        SELECT id, timestamp, card_type, card_number, formatted_number,
               expiration_month, expiration_year, cvv, format_type, length
        FROM generated_cards 
        ORDER BY timestamp DESC 
        LIMIT ?
    ''', (limit,))
    
    recent = [
        {
            'id': row[0],
            'timestamp': row[1],
            'card_type': row[2],
            'card_masked': mask_card(row[3]),
            'formatted_number': row[4],
            'expiry_month': row[5],
            'expiry_year': row[6],
            'cvv': row[7],
            'format_type': row[8],
            'length': row[9]
        }
        for row in cursor.fetchall()
    ]
    
    conn.close()
    return {
        'total': len(recent),
        'recent_generated': recent
    }

@app.get("/export/csv")
async def export_to_csv():
    """Export all data to CSV format"""
    conn = sqlite3.connect('card_validations.db')
    cursor = conn.cursor()
    
    cursor.execute('''
        SELECT timestamp, card_type, is_valid, luhn_total, fraud_risk, 
               expiration_month, expiration_year, length, cleaned_number
        FROM validations 
        ORDER BY timestamp DESC
    ''')
    
    csv_content = "Timestamp,Card Type,Status,Luhn Total,Fraud Risk,Exp Month,Exp Year,Length,Cleaned Number (First 4)\n"
    
    for row in cursor.fetchall():
        timestamp, card_type, is_valid, luhn_total, fraud_risk, exp_month, exp_year, length, cleaned = row
        status = "VALID" if is_valid else "INVALID"
        cleaned_display = cleaned[:4] + "****" if cleaned and len(cleaned) >= 4 else "N/A"
        csv_content += f'"{timestamp}","{card_type}","{status}",{luhn_total},"{fraud_risk}","{exp_month or ""}","{exp_year or ""}",{length},"{cleaned_display}"\n'
    
    conn.close()
    
    return {
        'filename': f'card_validations_{datetime.now().strftime("%Y%m%d_%H%M%S")}.csv',
        'csv_content': csv_content,
        'total_records': csv_content.count('\n') - 1
    }

@app.get("/search/{query}")
async def search_validations(query: str):
    """Search validations by card number, type, or status"""
    conn = sqlite3.connect('card_validations.db')
    cursor = conn.cursor()
    
    search_query = f"%{query}%"
    
    cursor.execute('''
        SELECT id, timestamp, card_number, card_type, is_valid, luhn_total, fraud_risk, length
        FROM validations 
        WHERE card_number LIKE ? 
           OR cleaned_number LIKE ?
           OR card_type LIKE ?
           OR fraud_risk LIKE ?
        ORDER BY timestamp DESC
        LIMIT 100
    ''', (search_query, search_query, search_query, search_query))
    
    results = [
        {
            'id': row[0],
            'timestamp': row[1],
            'card_masked': mask_card(row[2]),
            'card_type': row[3],
            'is_valid': bool(row[4]),
            'luhn_total': row[5],
            'fraud_risk': row[6],
            'length': row[7]
        }
        for row in cursor.fetchall()
    ]
    
    conn.close()
    
    return {
        'query': query,
        'total_found': len(results),
        'results': results
    }

@app.get("/health")
async def health_check():
    """Health check endpoint"""
    conn = sqlite3.connect('card_validations.db')
    cursor = conn.cursor()
    
    try:
        cursor.execute('SELECT COUNT(*) FROM validations')
        total_validations = cursor.fetchone()[0]
        
        cursor.execute('SELECT COUNT(*) FROM generated_cards')
        total_generated = cursor.fetchone()[0]
        
        return {
            'status': 'healthy',
            'database': 'connected',
            'total_validations': total_validations,
            'total_generated': total_generated,
            'timestamp': datetime.now().isoformat()
        }
    except Exception as e:
        return {
            'status': 'unhealthy',
            'error': str(e),
            'timestamp': datetime.now().isoformat()
        }
    finally:
        conn.close()

@app.get("/")
async def root():
    """Root endpoint with API info"""
    return {
        "name": "Credit Card Validator & Generator API",
        "version": "6.0",
        "description": "Complete CC validation and generation system",
        "endpoints": {
            "validation": {
                "POST /validate": "Validate single card",
                "POST /validate/batch": "Validate multiple cards"
            },
            "generation": {
                "POST /generate/single": "Generate single card",
                "POST /generate/bulk": "Generate multiple cards",
                "POST /generate/mixed": "Generate mixed card types",
                "GET /generate/test-cards": "Get test cards",
                "GET /generate/types": "Get available card types",
                "GET /generate/stats": "Get generation statistics"
            },
            "data": {
                "GET /all": "Get all data",
                "GET /stats": "Get statistics",
                "GET /recent": "Get recent validations",
                "GET /generated/recent": "Get recent generated cards",
                "GET /export/csv": "Export data as CSV",
                "GET /search/{query}": "Search validations"
            },
            "system": {
                "GET /health": "Health check",
                "GET /": "This info"
            }
        },
        "timestamp": datetime.now().isoformat()
    }

if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("PORT", 8000))
    uvicorn.run(app, host="0.0.0.0", port=port)