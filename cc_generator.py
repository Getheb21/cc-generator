import random
import datetime
from typing import List, Dict, Any, Optional
import json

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
            card_type = 'Visa'  # Default
        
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
        middle_length = card_length - len(prefix) - 1  # -1 untuk checksum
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
        current_year = datetime.datetime.now().year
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
            # Format: 3XXX XXXXXX XXXXX
            if len(card_number) == 15:
                return f"{card_number[:4]} {card_number[4:10]} {card_number[10:]}"
        elif len(card_number) == 16:
            # Format: XXXX XXXX XXXX XXXX
            groups = [card_number[i:i+4] for i in range(0, len(card_number), 4)]
            return ' '.join(groups)
        elif len(card_number) == 13:
            # Format: XXXX XXX XXX XXX
            return f"{card_number[:4]} {card_number[4:7]} {card_number[7:10]} {card_number[10:]}"
        elif len(card_number) == 19:
            # Format: XXXX XXXX XXXX XXXX XXX
            return f"{card_number[:4]} {card_number[4:8]} {card_number[8:12]} {card_number[12:16]} {card_number[16:]}"
        
        # Default formatting (group by 4)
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
        if format_type == 'pipe':
            # Format: 5518277840623423|08|2027|693
            formatted = card_number
            if include_expiry:
                formatted += f"|{expiry_month}|{expiry_year}"
                if include_cvv:
                    formatted += f"|{cvv}"
            elif include_cvv:
                formatted += f"|||{cvv}"
        
        elif format_type == 'slash':
            # Format: 5518277840623423/08/2027/693
            formatted = card_number
            if include_expiry:
                formatted += f"/{expiry_month}/{expiry_year}"
                if include_cvv:
                    formatted += f"/{cvv}"
            elif include_cvv:
                formatted += f"///{cvv}"
        
        elif format_type == 'dash':
            # Format: 5518-2778-4062-3423 08/2027 CVV:693
            formatted = self.format_card_number(card_number, card_type)
            if include_expiry:
                formatted += f" {expiry_month}/{expiry_year[-2:]}"
                if include_cvv:
                    formatted += f" CVV:{cvv}"
            elif include_cvv:
                formatted += f" CVV:{cvv}"
        
        else:  # plain
            formatted = card_number
        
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
            'is_valid': True,  # Karena sudah pakai Luhn
            'generated_at': datetime.datetime.now().isoformat()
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
            'MasterCard': ['51', '52', '53', '54', '55', '2221', '2720'],
            'American Express': ['34', '37'],
            'Discover': ['6011', '65'],
            'JCB': ['35'],
        }
        
        cards = []
        prefixes = test_prefixes.get(card_type, ['4'])  # Default ke Visa
        
        for _ in range(count):
            prefix = random.choice(prefixes)
            length = random.choice(self.card_types.get(card_type, {}).get('lengths', [16]))
            
            # Generate middle digits
            middle_length = length - len(prefix) - 1
            middle = ''.join([str(random.randint(0, 9)) for _ in range(middle_length)])
            
            # Calculate checksum
            base = prefix + middle
            checksum = self.luhn_checksum(base)
            card_number = base + str(checksum)
            
            # Generate expiry (2-4 tahun dari sekarang)
            current_year = datetime.datetime.now().year
            year = current_year + random.randint(2, 4)
            month = random.randint(1, 12)
            
            # Generate CVV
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

# Singleton instance
cc_generator = CCGenerator()