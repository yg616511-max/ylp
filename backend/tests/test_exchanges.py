from binance.exceptions import BinanceAPIError
"""
Exchange Integration Tests
"""

from unittest.mock import AsyncMock, patch

import pytest
from app.core.exchanges import (
    BinanceClient,
    ExchangeService,
    HuobiClient,
)


class TestBinanceClient:
    """Test Binance API client."""

    @pytest.fixture
    def binance_client(self):
        """Create Binance client with test credentials."""
        return BinanceClient(api_key="test_key", api_secret="test_secret")

    @pytest.mark.asyncio
    async def test_get_signature(self, binance_client):
        """Test signature generation."""
        params = {"symbol": "BTCUSDT", "side": "BUY", "quantity": "1.0"}
        signature = binance_client._generate_signature(params)
        assert isinstance(signature, str)
        assert len(signature) == 64  # SHA256 hex

    @pytest.mark.asyncio
    async def test_build_signed_params(self, binance_client):
        """Test building signed parameters."""
        params = {"symbol": "BTCUSDT", "side": "BUY"}
        signed = binance_client._build_signed_params(params)
        assert "signature" in signed
        assert "timestamp" in signed
        assert signed["symbol"] == "BTCUSDT"

    @pytest.mark.asyncio
    async def test_create_order_success(self, binance_client):
        """Test successful order creation."""
        mock_response = {
            "orderId": 123456789,
            "clientOrderId": "test_client_123",
            "symbol": "USDTUSDT",
            "status": "NEW",
            "side": "BUY",
            "type": "MARKET",
            "price": "0.0000",
            "origQty": "100.0000",
            "executedQty": "0.0000",
            "cummulativeQuoteQty": "0.0000",
            "time": 1234567890000,
        }

        with patch.object(
            binance_client, "_request", new_callable=AsyncMock
        ) as mock_request:
            mock_request.return_value = mock_response

            result = await binance_client.create_order(
                symbol="USDTUSDT",
                side="BUY",
                order_type="MARKET",
                quantity="100.0",
            )

            assert result["orderId"] == 123456789
            assert result["status"] == "NEW"
            mock_request.assert_called_once()

    @pytest.mark.asyncio
    async def test_create_order_api_error(self, binance_client):
        """Test order creation with API error."""
        with patch.object(
            binance_client, "_request", new_callable=AsyncMock
        ) as mock_request:
            mock_request.side_effect = BinanceAPIError(
                code=-1013, msg="Filter failure: LOT_SIZE"
            )

            with pytest.raises(BinanceAPIError) as exc_info:
                await binance_client.create_order(
                    symbol="USDTUSDT",
                    side="BUY",
                    order_type="MARKET",
                    quantity="100.0",
                )
            assert exc_info.value.code == -1013

    @pytest.mark.asyncio
    async def test_get_order_status(self, binance_client):
        """Test getting order status."""
        mock_response = {
            "orderId": 123456789,
            "clientOrderId": "test_client_123",
            "symbol": "USDTUSDT",
            "status": "FILLED",
            "side": "BUY",
            "executedQty": "100.0000",
            "cummulativeQuoteQty": "100.0000",
            "avgPrice": "1.0000",
        }

        with patch.object(
            binance_client, "_request", new_callable=AsyncMock
        ) as mock_request:
            mock_request.return_value = mock_response

            result = await binance_client.get_order_status(
                symbol="USDTUSDT", order_id=123456789
            )

            assert result["status"] == "FILLED"
            assert result["executedQty"] == "100.0000"

    @pytest.mark.asyncio
    async def test_withdraw_success(self, binance_client):
        """Test successful withdrawal."""
        mock_response = {
            "id": "withdraw_123",
            "amount": "100.0",
            "address": "0x123...",
            "network": "ERC20",
            "status": "PENDING",
        }

        with patch.object(
            binance_client, "_request", new_callable=AsyncMock
        ) as mock_request:
            mock_request.return_value = mock_response

            result = await binance_client.withdraw(
                coin="USDT",
                network="ERC20",
                address="0x123...",
                amount="100.0",
            )

            assert result["id"] == "withdraw_123"
            assert result["status"] == "PENDING"

    @pytest.mark.asyncio
    async def test_get_account_balance(self, binance_client):
        """Test getting account balance."""
        mock_response = {
            "balances": [
                {"asset": "USDT", "free": "1000.0", "locked": "0.0"},
                {"asset": "BTC", "free": "1.5", "locked": "0.1"},
            ]
        }

        with patch.object(
            binance_client, "_request", new_callable=AsyncMock
        ) as mock_request:
            mock_request.return_value = mock_response

            balances = await binance_client.get_account_balance()

            assert "USDT" in balances
            assert balances["USDT"]["free"] == "1000.0"


class TestHuobiClient:
    """Test Huobi/HTX API client."""

    @pytest.fixture
    def huobi_client(self):
        """Create Huobi client with test credentials."""
        return HuobiClient(api_key="test_key", api_secret="test_secret")

    @pytest.mark.asyncio
    async def test_get_signature(self, huobi_client):
        """Test signature generation."""
        params = {"AccessKeyId": "test_key", "SignatureMethod": "HmacSHA256"}
        signature = huobi_client._generate_signature(
            params, "POST", "/v1/order/orders/place"
        )
        assert isinstance(signature, str)

    @pytest.mark.asyncio
    async def test_create_order_success(self, huobi_client):
        """Test successful order creation."""
        mock_response = {
            "status": "ok",
            "data": "123456789",
        }

        with patch.object(
            huobi_client, "_request", new_callable=AsyncMock
        ) as mock_request:
            mock_request.return_value = mock_response

            result = await huobi_client.create_order(
                symbol="usdtusdt",
                side="buy",
                order_type="market",
                amount="100.0",
            )

            assert result["data"] == "123456789"

    @pytest.mark.asyncio
    async def test_get_order_status(self, huobi_client):
        """Test getting order status."""
        mock_response = {
            "status": "ok",
            "data": {
                "id": 123456789,
                "client-order-id": "test_123",
                "symbol": "usdtusdt",
                "state": "filled",
                "side": "buy",
                "type": "market",
                "field-amount": "100.0",
                "field-cash-amount": "100.0",
                "field-fees": "0.1",
            },
        }

        with patch.object(
            huobi_client, "_request", new_callable=AsyncMock
        ) as mock_request:
            mock_request.return_value = mock_response

            result = await huobi_client.get_order_status(order_id=123456789)

            assert result["data"]["state"] == "filled"

    @pytest.mark.asyncio
    async def test_withdraw_success(self, huobi_client):
        """Test successful withdrawal."""
        mock_response = {
            "status": "ok",
            "data": 987654321,
        }

        with patch.object(
            huobi_client, "_request", new_callable=AsyncMock
        ) as mock_request:
            mock_request.return_value = mock_response

            result = await huobi_client.withdraw(
                currency="usdt",
                chain="erc20",
                address="0x123...",
                amount="100.0",
            )

            assert result["data"] == 987654321


class TestExchangeService:
    """Test ExchangeService integration."""

    @pytest.fixture
    def exchange_service(self):
        """Create ExchangeService with mocked clients."""
        with (
            patch("app.core.exchanges.BinanceClient") as mock_binance,
            patch("app.core.exchanges.HuobiClient") as mock_huobi,
        ):
            mock_binance.return_value = AsyncMock()
            mock_huobi.return_value = AsyncMock()

            service = ExchangeService(
                binance_api_key="test",
                binance_api_secret="test",
                huobi_api_key="test",
                huobi_api_secret="test",
            )
            yield service, mock_binance.return_value, mock_huobi.return_value

    @pytest.mark.asyncio
    async def test_place_order_binance(self, exchange_service):
        """Test placing order via Binance."""
        service, mock_binance, mock_huobi = exchange_service

        mock_binance.create_order.return_value = {
            "orderId": 123456789,
            "clientOrderId": "client_123",
            "symbol": "USDTUSDT",
            "status": "NEW",
            "side": "BUY",
            "type": "MARKET",
            "origQty": "100.0",
            "price": "0.0",
        }

        result = await service.place_order(
            exchange="binance",
            symbol="USDT/USDT",
            side="BUY",
            order_type="MARKET",
            quantity="100.0",
        )

        assert result.exchange_order_id == "123456789"
        assert result.client_order_id == "client_123"
        mock_binance.create_order.assert_called_once()
        mock_huobi.create_order.assert_not_called()

    @pytest.mark.asyncio
    async def test_place_order_huobi(self, exchange_service):
        """Test placing order via Huobi."""
        service, _mock_binance, mock_huobi = exchange_service

        mock_huobi.create_order.return_value = {
            "status": "ok",
            "data": "987654321",
        }

        result = await service.place_order(
            exchange="huobi",
            symbol="usdtusdt",
            side="buy",
            order_type="market",
            quantity="100.0",
        )

        assert result.exchange_order_id == "987654321"
        mock_huobi.create_order.assert_called_once()

    @pytest.mark.asyncio
    async def test_place_order_invalid_exchange(self, exchange_service):
        """Test placing order with invalid exchange."""
        service, _, _ = exchange_service

        with pytest.raises(ValueError, match="Unsupported exchange"):
            await service.place_order(
                exchange="invalid",
                symbol="USDT/USDT",
                side="BUY",
                order_type="MARKET",
                quantity="100.0",
            )

    @pytest.mark.asyncio
    async def test_purchase_and_transfer(self, exchange_service):
        """Test purchase and auto-transfer flow."""
        service, mock_binance, _mock_huobi = exchange_service

        mock_binance.create_order.return_value = {
            "orderId": 123456789,
            "clientOrderId": "client_123",
            "symbol": "USDTUSDT",
            "status": "NEW",
            "side": "BUY",
            "type": "MARKET",
            "origQty": "100.0",
            "price": "0.0",
        }

        mock_binance.get_order_status.return_value = {
            "orderId": 123456789,
            "status": "FILLED",
            "executedQty": "100.0",
            "cummulativeQuoteQty": "100.0",
            "avgPrice": "1.0",
        }

        mock_binance.withdraw.return_value = {
            "id": "withdraw_123",
            "status": "PENDING",
        }

        result = await service.purchase_and_transfer(
            exchange="binance",
            symbol="USDT/USDT",
            total_usdt=100.0,
            withdrawal_address="0x123...",
            withdrawal_network="ERC20",
        )

        assert result["order_id"] == 123456789
        assert result["withdrawal_id"] == "withdraw_123"
        assert result["status"] == "WITHDRAWAL_PENDING"

    @pytest.mark.asyncio
    async def test_check_order_status(self, exchange_service):
        """Test checking order status."""
        service, mock_binance, _ = exchange_service

        mock_binance.get_order_status.return_value = {
            "orderId": 123456789,
            "status": "FILLED",
            "executedQty": "100.0",
            "cummulativeQuoteQty": "100.0",
            "avgPrice": "1.0",
        }

        status = await service.check_order_status("binance", "USDT/USDT", 123456789)

        assert status["status"] == "FILLED"
        assert status["executed_qty"] == "100.0"
