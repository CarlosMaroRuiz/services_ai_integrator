"""
Scoring module for evaluating reliability of search results.
"""
from typing import Dict
from datetime import datetime
from urllib.parse import urlparse

class ReliabilityScorer:
    """Calculate reliability scores for search results."""
    
    # Domain authority weights
    DOMAIN_SCORES = {
        ".edu": 30,
        ".gov": 25,
        ".org": 20,
        ".ac.uk": 30,
        ".edu.ar": 30,
        ".gob": 25,
    }
    
    # Educational keywords that boost score
    EDUCATIONAL_KEYWORDS = [
        "education", "learning", "teaching", "school", "university",
        "college", "academic", "research", "educación", "enseñanza",
        "aprendizaje", "escuela", "universidad"
    ]
    
    def score_result(self, url: str, title: str, snippet: str, metadata: Dict = None) -> float:
        """
        Calculate reliability score for a search result.
        
        Args:
            url: URL of the result
            title: Title of the result  
            snippet: Snippet/description
            metadata: Additional metadata
            
        Returns:
            Score from 0-100
        """
        score = 0.0
        
        # 1. Domain scoring (0-30 points)
        score += self._score_domain(url)
        
        # 2. Recency scoring (0-20 points)
        score += self._score_recency(metadata or {})
        
        # 3. Educational relevance (0-25 points)
        score += self._score_educational_relevance(title, snippet)
        
        # 4. License/Open Access (0-15 points)
        score += self._score_license(metadata or {})
        
        # 5. Authority indicators (0-10 points)
        score += self._score_authority(url, metadata or {})
        
        return min(score, 100.0)
    
    def _score_domain(self, url: str) -> float:
        """Score based on domain authority."""
        try:
            parsed = urlparse(url)
            domain = parsed.netloc.lower()
            
            for tld, score in self.DOMAIN_SCORES.items():
                if domain.endswith(tld):
                    return score
                    
            # Bonus for eric.ed.gov specifically
            if "eric.ed.gov" in domain:
                return 30
                
            return 5  # Base score for other domains
        except:
            return 0
    
    def _score_recency(self, metadata: Dict) -> float:
        """Score based on publication date (newer = better)."""
        pub_date = metadata.get("publication_date")
        if not pub_date:
            return 5  # Default if unknown
            
        try:
            if isinstance(pub_date, str):
                year = int(pub_date[:4])
            elif isinstance(pub_date, int):
                year = pub_date
            else:
                return 5
                
            current_year = datetime.now().year
            age = current_year - year
            
            if age <= 1:
                return 20
            elif age <= 3:
                return 15
            elif age <= 5:
                return 10
            elif age <= 10:
                return 5
            else:
                return 0
        except:
            return 5
    
    def _score_educational_relevance(self, title: str, snippet: str) -> float:
        """Score based on educational keywords."""
        text = (title + " " + snippet).lower()
        
        matches = sum(1 for keyword in self.EDUCATIONAL_KEYWORDS if keyword in text)
        
        return min(matches * 5, 25)
    
    def _score_license(self, metadata: Dict) -> float:
        """Score based on open access / license."""
        license_info = metadata.get("license", "").lower()
        
        if any(term in license_info for term in ["open access", "cc", "creative commons", "mit", "public domain"]):
            return 15
        elif "free" in license_info:
            return 10
        else:
            return 0
    
    def _score_authority(self, url: str, metadata: Dict) -> float:
        """Score based on authority indicators."""
        score = 0
        
        # Check for author information
        if metadata.get("author"):
            score += 5
            
        # Check for citations (if available)
        if metadata.get("citations"):
            score += 5
            
        return score
